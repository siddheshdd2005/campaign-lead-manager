import copy
import json
import secrets
import socket
import subprocess
import sys
import time
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import update

from backend.app.catalogue import CATALOGUE
from backend.app.config import settings
from backend.app.db import SessionLocal, engine, now
from backend.app.flows import action_id
from backend.app.inbox import backfill_inbox, ensure_inbox_schema, inbox_rows, stream_state
from backend.app.models import Conversation, Customer, Message, User
from backend.app.security import create_session


def make_thread(db, mode="live", state="awaiting_reply", snapshot=True):
    customer = Customer(phone="+999" + secrets.token_hex(8), name="Inbox test")
    db.add(customer)
    db.flush()
    conv = Conversation(
        customer_id=customer.id,
        mode=mode,
        language="en",
        state=state,
        node="opening",
        product="home_loan",
        flow_snapshot={**copy.deepcopy(CATALOGUE), "source_campaign": "home_loan"} if snapshot else {},
    )
    db.add(conv)
    db.flush()
    db.add(
        Message(
            customer_id=customer.id,
            conversation_id=conv.id,
            direction="outbound",
            kind="template",
            state="delivered",
            body="Opening",
            dedupe_key="initial:" + conv.id,
        )
    )
    db.flush()
    return conv


def reply(db, conv, body="Hello", kind="text", selection="", stamp=None):
    msg = Message(
        customer_id=conv.customer_id,
        conversation_id=conv.id,
        direction="inbound",
        kind=kind,
        body=body,
        state="received",
        dedupe_key=secrets.token_hex(16),
        payload={"selection": selection, "timestamp": str(int((stamp or now()).timestamp()))},
    )
    db.add(msg)
    db.flush()
    return msg


def ids(db, user=None):
    return [r["id"] for r in inbox_rows(db, user or db.get(User, "test-admin"))]


def test_unanswered_and_delivery_receipts_are_not_inbox_responses():
    with SessionLocal() as db:
        make_thread(db)
        assert ids(db) == []


@pytest.mark.parametrize(
    "body", ["STOP", " stop ", "Stop", "unsubscribe", "opt out", "बंद करें", "संदेश बंद करें", "रोकें"]
)
@pytest.mark.parametrize("kind", ["text", "button", "interactive"])
def test_stop_only_conversations_stay_hidden(body, kind):
    with SessionLocal() as db:
        conv = make_thread(db)
        reply(db, conv, body, kind)
        assert ids(db) == []


@pytest.mark.parametrize(
    "kind,body",
    [
        ("text", "I need details"),
        ("text", "No thanks"),
        ("text", "👍"),
        ("button", "Check Now"),
        ("interactive", "Interested"),
        ("image", "[Customer sent image]"),
        ("audio", "[Customer sent audio]"),
        ("document", "[Customer sent document]"),
        ("video", "[Customer sent video]"),
        ("reaction", "[Customer sent reaction]"),
        ("location", "[Customer sent location]"),
        ("contacts", "[Customer sent contacts]"),
        ("sticker", "[Customer sent sticker]"),
    ],
)
def test_non_stop_customer_interactions_qualify(kind, body):
    with SessionLocal() as db:
        conv = make_thread(db)
        reply(db, conv, body, kind)
        assert ids(db) == [conv.id]


@pytest.mark.parametrize("kind", ["system", "status", "notification", "error"])
def test_system_notifications_do_not_qualify(kind):
    with SessionLocal() as db:
        conv = make_thread(db)
        reply(db, conv, "System notice", kind)
        assert ids(db) == []


def test_stop_action_with_a_custom_label_is_not_a_qualifying_button():
    with SessionLocal() as db:
        conv = make_thread(db)
        reply(db, conv, "Cancel messages", "button", action_id(conv, 1))
        assert ids(db) == []


def test_interested_button_uses_frozen_workflow_not_current_catalogue():
    with SessionLocal() as db:
        conv = make_thread(db)
        flow = copy.deepcopy(conv.flow_snapshot)
        flow["campaigns"]["home_loan"]["languages"]["en"]["options"] = [
            {"label": "Custom stop", "next": "stop"},
            {"label": "Custom interested", "next": "home.purpose"},
        ]
        conv.flow_snapshot = flow
        db.flush()
        reply(db, conv, "Custom interested", "button", action_id(conv, 1))
        assert ids(db) == [conv.id]


def test_stop_after_a_real_response_keeps_history_visible_and_stopped():
    with SessionLocal() as db:
        conv = make_thread(db)
        reply(db, conv)
        reply(db, conv, "STOP", "button")
        conv.state = "stopped"
        db.flush()
        assert ids(db) == [conv.id]
        assert inbox_rows(db, db.get(User, "test-admin"))[0]["state"] == "stopped"


def test_later_non_stop_response_can_qualify_a_previously_stop_only_thread():
    with SessionLocal() as db:
        conv = make_thread(db)
        reply(db, conv, "Stop", "button")
        conv.state = "stopped"
        db.flush()
        assert ids(db) == []
        reply(db, conv, "Please clarify")
        assert ids(db) == [conv.id]


def test_eligibility_is_removed_if_only_qualifying_message_is_deleted():
    with SessionLocal() as db:
        conv = make_thread(db)
        msg = reply(db, conv)
        reply(db, conv, "STOP", "button")
        assert ids(db) == [conv.id]
        db.delete(msg)
        db.flush()
        assert ids(db) == []


def test_eligibility_recomputed_when_response_is_corrected_to_stop():
    with SessionLocal() as db:
        conv = make_thread(db)
        msg = reply(db, conv)
        assert ids(db) == [conv.id]
        msg.body = "STOP"
        db.flush()
        assert ids(db) == []


def test_executives_only_see_assigned_eligible_threads():
    with SessionLocal() as db:
        executive = User(
            id="inbox-exec",
            email="exec@example.test",
            name="Executive",
            role="executive",
            password_hash="unused",
        )
        db.add(executive)
        db.flush()
        owned = make_thread(db)
        owned.assigned_to = executive.id
        reply(db, owned)
        other = make_thread(db)
        reply(db, other)
        unanswered = make_thread(db)
        unanswered.assigned_to = executive.id
        db.flush()
        assert ids(db, executive) == [owned.id]
        assert set(ids(db)) == {owned.id, other.id}


def test_order_tracks_latest_customer_activity_including_later_stop():
    with SessionLocal() as db:
        older = make_thread(db)
        reply(db, older, stamp=now() - timedelta(days=3))
        newer = make_thread(db)
        reply(db, newer, stamp=now() - timedelta(days=1))
        assert ids(db) == [newer.id, older.id]
        reply(db, older, "STOP", "button", stamp=now())
        assert ids(db) == [older.id, newer.id]


def test_historical_backfill_is_complete_and_idempotent(client):
    with SessionLocal() as db:
        good = make_thread(db)
        a = reply(db, good, "Interested", "button")
        stopped = make_thread(db)
        b = reply(db, stopped, "Stop", "button")
        untouched = make_thread(db)
        db.commit()
        for msg in [a, b]:
            legacy = {
                k: v for k, v in msg.payload.items() if k not in ["inbox_qualifying", "client_activity_at"]
            }
            db.execute(update(Message).where(Message.id == msg.id).values(payload=legacy))
        db.commit()
        db.expire_all()
        counts = backfill_inbox(db, force=True)
        assert counts["processed"] == 2 and counts["qualifying_messages"] == 1
        assert ids(db) == [good.id]
        assert backfill_inbox(db) == counts
        assert db.get(Conversation, untouched.id).state == "awaiting_reply"


def test_filter_applies_before_limiting_and_does_not_cap_qualified_history():
    with SessionLocal() as db:
        expected = set()
        for _ in range(105):
            conv = make_thread(db, snapshot=False)
            reply(db, conv)
            expected.add(conv.id)
        for _ in range(110):
            make_thread(db, snapshot=False)
        assert set(ids(db)) == expected


def test_empty_text_does_not_qualify():
    with SessionLocal() as db:
        conv = make_thread(db)
        reply(db, conv, "   ")
        assert ids(db) == []


def test_simulations_follow_same_inbox_filter_but_detail_remains_available(client):
    response = client.post("/api/test-lab", json={"campaign_key": "home_loan", "language": "en"})
    cid = response.json()["conversation_id"]
    assert not any(c["id"] == cid for c in client.get("/api/conversations").json())
    detail = client.get("/api/conversations/" + cid).json()
    assert detail["choices"]
    choice = detail["choices"][0]
    assert (
        client.post(
            "/api/conversations/" + cid + "/simulate",
            json={"text": choice["label"], "choice_id": choice["id"]},
        ).status_code
        == 200
    )
    assert any(c["id"] == cid for c in client.get("/api/conversations").json())


def test_stream_requires_authentication(client):
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as anonymous:
        assert anonymous.get("/api/inbox/events").status_code == 401


def test_revision_only_changes_when_transaction_commits(client):
    with SessionLocal() as db:
        user = db.get(User, "test-admin")
        token, session = create_session(db, user)
        db.commit()
        sid = session.id
        conv = make_thread(db)
        db.commit()
        before = stream_state(sid)
        reply(db, conv)
        assert stream_state(sid) == before
        db.rollback()
        assert stream_state(sid) == before
        conv = make_thread(db)
        db.commit()
        before = stream_state(sid)
        msg = reply(db, conv)
        db.commit()
        assert stream_state(sid) != before
        before = stream_state(sid)
        db.delete(msg)
        db.commit()
        assert stream_state(sid) != before
        db.delete(session)
        db.commit()
        assert stream_state(sid) is None


def test_stream_does_not_expose_messages_or_contact_details(client, monkeypatch):
    from backend.app import api as api_module

    async def finite(request, sid):
        yield 'event: inbox\ndata: {"revision":"test-revision"}\n\n'

    monkeypatch.setattr(api_module, "inbox_events", finite)
    response = client.get("/api/inbox/events")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    assert response.text == 'event: inbox\ndata: {"revision":"test-revision"}\n\n'


def test_real_http_stream_pushes_add_and_remove_without_page_refresh(tmp_path):
    ensure_inbox_schema(engine)
    with SessionLocal() as db:
        conv = make_thread(db)
        db.commit()
        cid = conv.id
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    log = (tmp_path / "uvicorn.log").open("w+")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.app.main:app",
            "--fd",
            str(sock.fileno()),
            "--no-access-log",
            "--log-level",
            "warning",
        ],
        pass_fds=(sock.fileno(),),
        stdout=log,
        stderr=log,
    )
    sock.close()
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=8) as browser:
            for _ in range(100):
                try:
                    if browser.get("/health", timeout=0.3).status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(0.1)
            else:
                log.seek(0)
                pytest.fail(log.read())
            assert (
                browser.post(
                    "/api/auth/login",
                    json={"email": settings.admin_email, "password": settings.admin_password},
                ).status_code
                == 200
            )
            with browser.stream("GET", "/api/inbox/events") as stream:
                assert stream.status_code == 200
                lines = stream.iter_lines()

                def revision():
                    for line in lines:
                        if line.startswith("data: "):
                            return json.loads(line[6:])["revision"]
                    pytest.fail("Stream closed before an inbox notification")

                before = revision()
                with SessionLocal() as db:
                    msg = reply(db, db.get(Conversation, cid))
                    db.commit()
                    message_id = msg.id
                assert revision() != before
                assert any(c["id"] == cid for c in browser.get("/api/conversations").json())
                with SessionLocal() as db:
                    reply(db, db.get(Conversation, cid), "Stop", "button")
                    db.delete(db.get(Message, message_id))
                    db.commit()
                revision()
                assert not any(c["id"] == cid for c in browser.get("/api/conversations").json())
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        log.close()


def test_backfill_resumes_for_legacy_rows_added_after_marker(client):
    with SessionLocal() as db:
        backfill_inbox(db)
        conv = make_thread(db)
        message = reply(db, conv)
        db.commit()
        db.execute(update(Message).where(Message.id == message.id).values(payload={}))
        db.commit()
        db.expire_all()
        backfill_inbox(db)
        assert ids(db) == [conv.id]
