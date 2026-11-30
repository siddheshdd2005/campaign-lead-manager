import hashlib
import json
import re
from datetime import datetime, timezone

from sqlalchemy import select

from .catalogue import CATALOGUE
from .db import now
from .imports import enqueue
from .models import Conversation, Customer, DeliveryEvent, Lead, Message, Recipient


def node_content(conversation):
    flow = conversation.flow_snapshot
    if conversation.node == "opening":
        campaign_key = flow["source_campaign"]
        languages = flow["campaigns"][campaign_key]["languages"]
        # A customer can request Hindi after an English-only opening. Keep the
        # reviewed opening in English; subsequent shared nodes support Hindi.
        return languages.get(conversation.language) or languages["en"]
    return flow["nodes"][conversation.node]["languages"][conversation.language]


def action_id(conversation, index):
    return f"mf|{conversation.id}|{conversation.version}|{conversation.node}|{index}"


def wire_message(conversation, customer, content):
    base = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": customer.phone.lstrip("+")}
    options = content.get("options", [])
    if not options:
        return {**base, "type": "text", "text": {"body": content["body"]}}
    interactive = {
        "type": "list" if content.get("kind") == "List" else "button",
        "body": {"text": content["body"]},
    }
    if content.get("footer"):
        interactive["footer"] = {"text": content["footer"]}
    if interactive["type"] == "list":
        interactive["action"] = {
            "button": content["list_button"],
            "sections": [
                {
                    "rows": [
                        {"id": action_id(conversation, i), "title": o["label"]} for i, o in enumerate(options)
                    ]
                }
            ],
        }
    else:
        interactive["action"] = {
            "buttons": [
                {"type": "reply", "reply": {"id": action_id(conversation, i), "title": o["label"]}}
                for i, o in enumerate(options)
            ]
        }
    return {**base, "type": "interactive", "interactive": interactive}


def create_lead(db, conversation):
    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if not lead:
        lead = Lead(
            conversation_id=conversation.id,
            customer_id=conversation.customer_id,
            campaign_id=conversation.campaign_id,
            product=conversation.product,
            answers=conversation.answers,
        )
        db.add(lead)
        db.flush()
    return lead


def stop_node(conversation):
    flow = conversation.flow_snapshot
    campaign = flow["campaigns"][flow["source_campaign"]]
    return campaign.get("opt_out_node", "stop")


def enter_node(db, conversation, target):
    if target == "$product_start":
        target = conversation.flow_snapshot["product_start"][conversation.product]
    elif target == "$resume":
        target = conversation.resume_node or "contact"
    conversation.node = target
    conversation.version += 1
    conversation.updated_at = now()
    customer = db.get(Customer, conversation.customer_id)
    definition = (
        conversation.flow_snapshot["campaigns"][conversation.flow_snapshot["source_campaign"]]
        if target == "opening"
        else conversation.flow_snapshot["nodes"][target]
    )
    handover = definition.get("handover") or {
        "callback.ack": "telephone",
        "chat.ack": "chat",
        "enquiry.ack": "enquiry",
    }.get(target)
    opt_out = target == "stop" or definition.get("opt_out", False)
    if handover:
        lead = create_lead(db, conversation)
        lead.answers = conversation.answers
        lead.product = conversation.product
        lead.contact_preference = handover
        lead.status = "Callback Required" if handover == "telephone" else "New Lead"
        conversation.state = "human"
    elif opt_out:
        conversation.state = "stopped"
        if conversation.mode == "live":
            customer.suppressed = True
            customer.suppression_reason = "Customer requested promotional opt-out"
            for c in db.scalars(
                select(Conversation).where(
                    Conversation.customer_id == customer.id, Conversation.mode == "live"
                )
            ):
                c.state = "stopped"
            for recipient in db.scalars(
                select(Recipient).where(
                    Recipient.customer_id == customer.id, Recipient.state.in_(["queued", "prepared"])
                )
            ):
                recipient.state = "skipped"
                recipient.reason = "Opted out"
            for m in db.scalars(
                select(Message).where(
                    Message.customer_id == customer.id,
                    Message.direction == "outbound",
                    Message.state.in_(["queued", "held"]),
                )
            ):
                m.state = "cancelled"
    else:
        conversation.state = "awaiting_reply"
    content = node_content(conversation)
    key = f"flow:{conversation.id}:{conversation.version}"
    msg = Message(
        conversation_id=conversation.id,
        customer_id=customer.id,
        recipient_id=conversation.recipient_id,
        direction="outbound",
        dedupe_key=key,
        kind="interactive" if content["options"] else "text",
        body=content["body"],
        payload={
            "wire": wire_message(conversation, customer, content),
            "options": content["options"],
            "version": conversation.version,
            "allow_optout": opt_out,
        },
    )
    db.add(msg)
    db.flush()
    enqueue(db, "send:" + msg.id, "send", {"message_id": msg.id})


def normalized(text):
    return re.sub(r"\s+", " ", text.strip()).casefold()


STOP_WORDS = {"stop", "unsubscribe", "opt out", "opt-out", "बंद करें", "बंद", "संदेश बंद करें", "रोकें", "मत भेजें"}
TEAM_WORDS = {"team", "human", "executive", "talk to team", "टीम", "टीम से बात", "एग्ज़ीक्यूटिव"}


def inbound(db, event, mode="live", conversation_id=None):
    provider_id = event["id"]
    if db.scalar(select(Message.id).where(Message.provider_id == provider_id)):
        return
    phone = "+" + event["from"].lstrip("+")
    customer = db.scalar(select(Customer).where(Customer.phone == phone).with_for_update())
    if not customer:
        customer = Customer(phone=phone)
        db.add(customer)
        db.flush()
    stamp = datetime.fromtimestamp(
        int(event.get("timestamp", datetime.now(timezone.utc).timestamp())), timezone.utc
    ).replace(tzinfo=None)
    if mode == "live":
        customer.last_inbound_at = max(customer.last_inbound_at or stamp, stamp)
    if not conversation_id and event.get("context", {}).get("id"):
        source = db.scalar(
            select(Message).where(
                Message.provider_id == event["context"]["id"], Message.customer_id == customer.id
            )
        )
        if source:
            conversation_id = source.conversation_id
    query = select(Conversation).where(Conversation.customer_id == customer.id, Conversation.mode == mode)
    if conversation_id:
        query = query.where(Conversation.id == conversation_id)
    conversation = db.scalar(query.order_by(Conversation.created_at.desc()).limit(1).with_for_update())
    if not conversation:
        conversation = Conversation(
            customer_id=customer.id,
            mode=mode,
            language=customer.language,
            node="contact",
            flow_snapshot={**CATALOGUE, "source_campaign": "loans_insurance"},
        )
        db.add(conversation)
        db.flush()
    kind = event.get("type", "text")
    text, choice = "", ""
    if kind == "text":
        text = event.get("text", {}).get("body", "")
    elif kind == "button":
        text = event.get("button", {}).get("text", "")
        choice = event.get("button", {}).get("payload", "")
    elif kind == "interactive":
        reply = (
            event.get("interactive", {}).get("button_reply")
            or event.get("interactive", {}).get("list_reply")
            or {}
        )
        text, choice = reply.get("title", ""), reply.get("id", "")
    else:
        text = "[Customer sent " + kind + "]"
    msg = Message(
        conversation_id=conversation.id,
        customer_id=customer.id,
        recipient_id=conversation.recipient_id,
        direction="inbound",
        provider_id=provider_id,
        dedupe_key="inbound:" + provider_id,
        kind=kind,
        body=text[:10000],
        state="received",
        payload={"selection": choice, "timestamp": event.get("timestamp")},
    )
    db.add(msg)
    if conversation.recipient_id:
        db.get(Recipient, conversation.recipient_id).responded = True
    value = normalized(text)
    if value in STOP_WORDS:
        if conversation.state != "stopped":
            enter_node(db, conversation, stop_node(conversation))
        return
    if conversation.state in ["stopped", "closed"] or (mode == "live" and customer.suppressed):
        return
    if conversation.state == "human":
        conversation.updated_at = now()
        return
    content = node_content(conversation)
    if choice:
        try:
            prefix, cid, version, node, index = choice.split("|")
            index = int(index)
            if (
                prefix != "mf"
                or cid != conversation.id
                or node != conversation.node
                or int(version) != conversation.version
            ):
                return  # stale/replayed selection cannot advance another step
            selected = content["options"][index] if index >= 0 else None
        except (ValueError, IndexError, KeyError):
            selected = None
    else:
        selected = next((o for o in content.get("options", []) if normalized(o["label"]) == value), None)
    if not selected and value in TEAM_WORDS:
        create_lead(db, conversation)
        enter_node(db, conversation, "contact")
        return
    if not selected and value in ["english", "en", "hindi", "hi", "हिंदी", "हिन्दी"]:
        conversation.language = "hi" if value in ["hindi", "hi", "हिंदी", "हिन्दी"] else "en"
        enter_node(db, conversation, conversation.node)
        return
    if not selected:
        conversation.unclear_count += 1
        if conversation.unclear_count > 1:
            enter_node(db, conversation, "chat.ack")
        else:
            conversation.resume_node = conversation.node
            enter_node(db, conversation, "help")
        return
    if conversation.node == "opening" and selected["next"] != "stop":
        create_lead(db, conversation)
    definition = (
        conversation.flow_snapshot["campaigns"][conversation.flow_snapshot["source_campaign"]]
        if conversation.node == "opening"
        else conversation.flow_snapshot["nodes"][conversation.node]
    )
    capture = definition.get("capture")
    if capture:
        conversation.answers = {**conversation.answers, capture: selected["label"]}
    if conversation.node == "personal.language":
        conversation.language = "hi" if content["options"].index(selected) == 1 else "en"
    if conversation.node in conversation.flow_snapshot["selection_products"] and selected["next"] != "stop":
        conversation.product = conversation.flow_snapshot["selection_products"][conversation.node][
            content["options"].index(selected)
        ]
    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if lead:
        lead.answers = conversation.answers
        lead.product = conversation.product
    conversation.unclear_count = 0 if conversation.node != "help" else conversation.unclear_count
    enter_node(db, conversation, selected["next"])


def apply_delivery(db, message):
    events = db.scalars(
        select(DeliveryEvent)
        .where(DeliveryEvent.provider_id == message.provider_id)
        .order_by(DeliveryEvent.timestamp)
    ).all()
    ranking = {"queued": 0, "sending": 1, "submitted": 2, "sent": 3, "failed": 3, "delivered": 4, "read": 5}
    for event in events:
        if ranking.get(event.status, -1) >= ranking.get(message.state, 0):
            message.state = event.status
            message.error = event.error
            if message.kind == "template" and message.recipient_id:
                recipient = db.get(Recipient, message.recipient_id)
                recipient.state = event.status
                recipient.reason = event.error


def process_webhook(db, payload):
    from .config import settings
    from .security import secret_value

    phone_id = secret_value(db, "whatsapp_phone_number_id", settings.whatsapp_phone_number_id)
    waba = secret_value(db, "whatsapp_waba_id", settings.whatsapp_waba_id)
    for entry in payload.get("entry", []):
        if str(entry.get("id")) != waba:
            continue
        for change in entry.get("changes", []):
            value = change.get("value", {})
            if str(value.get("metadata", {}).get("phone_number_id", "")) != phone_id:
                continue
            for message in value.get("messages", []):
                inbound(db, message)
            for status in value.get("statuses", []):
                digest = hashlib.sha256(json.dumps(status, sort_keys=True).encode()).hexdigest()
                if not db.get(DeliveryEvent, digest):
                    errors = status.get("errors", [])
                    db.add(
                        DeliveryEvent(
                            id=digest,
                            provider_id=status["id"],
                            status=status["status"],
                            timestamp=datetime.fromtimestamp(int(status["timestamp"]), timezone.utc).replace(
                                tzinfo=None
                            ),
                            error="; ".join("Meta error " + str(e.get("code", "")) for e in errors),
                        )
                    )
                    db.flush()
                message = db.scalar(select(Message).where(Message.provider_id == status["id"]))
                if message:
                    apply_delivery(db, message)
