"""Inbox qualification, historical backfill, and authenticated change events."""

import json
from datetime import datetime, timedelta, timezone

import anyio
from sqlalchemy import String, case, cast, event, func, or_, select, text
from sqlalchemy.orm import Session

from .db import SessionLocal, now
from .models import Conversation, Customer, LoginSession, Message, User
from .security import setting_value, store_setting

FILTER_KEY = "inbox_filter_v1"
REVISION_KEY = "inbox_revision_v1"


def qualifies_response(conversation, kind, body, payload):
    from .flows import STOP_WORDS, normalized

    if kind in {"system", "notification", "status", "error"}:
        return False
    if normalized(body or "") in STOP_WORDS:
        return False
    selection = (payload or {}).get("selection", "")
    if selection and conversation is not None:
        try:
            prefix, cid, _, node, index = selection.split("|")
            if prefix == "mf" and cid == conversation.id and int(index) >= 0:
                flow = conversation.flow_snapshot
                definition = (
                    flow["campaigns"][flow["source_campaign"]] if node == "opening" else flow["nodes"][node]
                )
                # A stopped action is authoritative even when its button has a custom label.
                language = definition["languages"].get(conversation.language, {})
                options = language.get("options", [])
                if int(index) < len(options):
                    target = options[int(index)].get("next")
                    if target == "stop" or flow.get("nodes", {}).get(target, {}).get("opt_out"):
                        return False
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    return bool((body or "").strip() or selection) if kind == "text" else True


def annotate_inbound(db, message):
    conversation = db.get(Conversation, message.conversation_id) if message.conversation_id else None
    payload = dict(message.payload or {})
    payload["inbox_qualifying"] = qualifies_response(conversation, message.kind, message.body, payload)
    try:
        stamp = datetime.fromtimestamp(int(payload["timestamp"]), timezone.utc).replace(tzinfo=None)
    except (KeyError, ValueError, TypeError, OverflowError, OSError):
        stamp = message.created_at or now()
    payload["client_activity_at"] = stamp.isoformat()
    if payload != message.payload:
        message.payload = payload
    return payload["inbox_qualifying"]


@event.listens_for(Session, "before_flush")
def classify_changed_inbound(db, flush_context, instances):
    for item in list(db.new) + list(db.dirty):
        if isinstance(item, Message) and item.direction == "inbound":
            annotate_inbound(db, item)


def ensure_inbox_schema(engine):
    # Triggers publish changes from both processes, bulk updates and record deletions.
    # A notification becomes visible only when the same transaction commits.
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_messages_inbox_activity "
                "ON messages(direction, conversation_id, created_at)"
            )
        )
        for table, actions in {
            "messages": ("INSERT", "UPDATE", "DELETE"),
            "conversations": ("UPDATE", "DELETE"),
            "customers": ("UPDATE", "DELETE"),
            "users": ("UPDATE", "DELETE"),
        }.items():
            for action in actions:
                connection.execute(
                    text(f"""
                    CREATE TRIGGER IF NOT EXISTS inbox_v1_{table}_{action.lower()}
                    AFTER {action} ON {table}
                    BEGIN
                      INSERT INTO settings(key,value)
                      VALUES('{REVISION_KEY}',json_object('value',lower(hex(randomblob(16)))))
                      ON CONFLICT(key) DO UPDATE SET value=excluded.value;
                    END
                """)
                )


def backfill_inbox(db, force=False):
    previous = setting_value(db, FILTER_KEY, {})
    query = select(Message).where(Message.direction == "inbound")
    resume = not force and previous.get("version") == 1
    if resume:
        query = query.where(
            or_(
                Message.payload["inbox_qualifying"].as_boolean().is_(None),
                Message.payload["client_activity_at"].as_string().is_(None),
            )
        )
    counts = dict(previous) if resume else {"version": 1, "processed": 0, "qualifying_messages": 0}
    processed = 0
    with db.no_autoflush:
        for message in db.scalars(query):
            processed += 1
            counts["processed"] += 1
            counts["qualifying_messages"] += int(annotate_inbound(db, message))
    if resume and not processed:
        return previous
    store_setting(db, FILTER_KEY, counts)
    db.commit()
    return counts


def inbox_rows(db, user):
    qualifying = Message.payload["inbox_qualifying"].as_boolean().is_(True)
    activity = (
        select(
            Message.conversation_id.label("conversation_id"),
            func.max(
                func.coalesce(
                    Message.payload["client_activity_at"].as_string(), cast(Message.created_at, String)
                )
            ).label("last_customer_activity_at"),
        )
        .where(Message.direction == "inbound")
        .group_by(Message.conversation_id)
        .having(func.max(case((qualifying, 1), else_=0)) == 1)
        .subquery()
    )
    # Project only list fields: never load the large frozen workflow snapshots here.
    query = (
        select(
            Conversation.id,
            Conversation.campaign_id,
            Conversation.product,
            Conversation.language,
            Conversation.mode,
            Conversation.state,
            Conversation.node,
            Conversation.assigned_to,
            Conversation.updated_at,
            activity.c.last_customer_activity_at,
            Customer.id.label("customer_id"),
            Customer.name,
            Customer.phone,
            Customer.last_inbound_at,
        )
        .join(activity, activity.c.conversation_id == Conversation.id)
        .join(Customer, Customer.id == Conversation.customer_id)
        .order_by(activity.c.last_customer_activity_at.desc(), Conversation.id.desc())
    )
    if user.role == "executive":
        query = query.where(Conversation.assigned_to == user.id)
    result = []
    for row in db.execute(query).mappings():
        item = {
            key: row[key]
            for key in (
                "id",
                "campaign_id",
                "product",
                "language",
                "mode",
                "state",
                "node",
                "assigned_to",
                "updated_at",
                "last_customer_activity_at",
            )
        }
        item["customer"] = {"id": row["customer_id"], "name": row["name"], "phone": row["phone"]}
        item["window_open"] = row["mode"] == "simulation" or bool(
            row["last_inbound_at"] and row["last_inbound_at"] > now() - timedelta(hours=24)
        )
        result.append(item)
    return result


def stream_state(session_id):
    with SessionLocal() as db:
        session = db.get(LoginSession, session_id)
        if not session or session.expires_at <= now():
            return None
        user = db.get(User, session.user_id)
        if not user or not user.active:
            return None
        return str(setting_value(db, REVISION_KEY, "0"))


async def inbox_events(request, session_id):
    revision = None
    heartbeat = 0
    yield "retry: 1500\n\n"
    while not await request.is_disconnected():
        current = await anyio.to_thread.run_sync(stream_state, session_id)
        if current is None:
            yield "event: session-expired\ndata: {}\n\n"
            return
        if current != revision:
            revision = current
            yield "event: inbox\ndata: " + json.dumps({"revision": revision}) + "\n\n"
        elif heartbeat >= 15:
            yield ": keepalive\n\n"
            heartbeat = 0
        heartbeat += 1
        await anyio.sleep(1)
