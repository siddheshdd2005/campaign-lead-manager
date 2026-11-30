import copy
import hashlib
import hmac
import io
import json
import secrets
import time
from collections import deque
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select

from backend.app.catalogue import CATALOGUE
from backend.app.config import settings
from backend.app.db import SessionLocal, now
from backend.app.flows import action_id, apply_delivery, inbound, node_content
from backend.app.main import app
from backend.app.models import (
    Campaign,
    Conversation,
    Customer,
    DeliveryEvent,
    ImportBatch,
    Job,
    Lead,
    Message,
    Recipient,
    TemplateBinding,
    User,
    WebhookEvent,
)
from backend.app.security import password_hash, setting_value, store_setting
from backend.app.whatsapp import ProviderError, WhatsApp
from backend.app.worker import recover, run_once, send_message


def lab(db, key, lang="en"):
    customer = Customer(phone="+999" + str(secrets.randbelow(10**15)).zfill(15), name="Test", language=lang)
    db.add(customer)
    db.flush()
    conv = Conversation(
        customer_id=customer.id,
        mode="simulation",
        language=lang,
        product=CATALOGUE["campaigns"][key].get("product", key if key in CATALOGUE["product_start"] else ""),
        flow_snapshot={**copy.deepcopy(CATALOGUE), "source_campaign": key},
    )
    db.add(conv)
    db.flush()
    return conv


def choose(db, c, index=0, provider_id=None):
    option = node_content(c)["options"][index]
    event = {
        "id": provider_id or "reply." + secrets.token_hex(10),
        "from": db.get(Customer, c.customer_id).phone.lstrip("+"),
        "timestamp": str(int(time.time())),
        "type": "interactive",
        "interactive": {"button_reply": {"id": action_id(c, index), "title": option["label"]}},
    }
    inbound(db, event, mode=c.mode, conversation_id=c.id)
    db.flush()
    return event


def walk_edges():
    result = []
    for key, definition in CATALOGUE["campaigns"].items():
        for language in definition["languages"]:
            product = definition.get("product", key if key in CATALOGUE["product_start"] else "")
            queue = deque([("opening", product, language, ())])
            seen = set()
            while queue:
                node, product, lang, path = queue.popleft()
                state = (node, product, lang)
                if state in seen:
                    continue
                seen.add(state)
                content = (
                    definition["languages"][lang]
                    if node == "opening"
                    else CATALOGUE["nodes"][node]["languages"][lang]
                )
                for i, option in enumerate(content["options"]):
                    target = option["next"]
                    newproduct = product
                    newlang = lang
                    if node in CATALOGUE["selection_products"] and target != "stop":
                        newproduct = CATALOGUE["selection_products"][node][i]
                    if node == "personal.language":
                        newlang = "hi" if i == 1 else "en"
                    if target == "$product_start":
                        target = CATALOGUE["product_start"][newproduct]
                    if target == "$resume":
                        continue
                    nextpath = path + (i,)
                    result.append((key, language, nextpath, target, newproduct, newlang))
                    if target not in ["stop", "chat.ack", "callback.ack", "enquiry.ack"]:
                        queue.append((target, newproduct, newlang, nextpath))
    return result


EDGES = walk_edges()


@pytest.mark.parametrize(
    "key,language,path,target,product,final_lang",
    EDGES,
    ids=[f"{k}-{l}-" + ".".join(map(str, p)) for k, l, p, *_ in EDGES],
)
def test_every_reachable_option(key, language, path, target, product, final_lang):
    with SessionLocal() as db:
        c = lab(db, key, language)
        for index in path:
            choose(db, c, index)
        assert (c.node, c.product, c.language) == (target, product, final_lang)
        content = node_content(c)
        outbound = db.scalar(
            select(Message)
            .where(Message.conversation_id == c.id, Message.direction == "outbound")
            .order_by(Message.created_at.desc())
        )
        assert outbound.body == content["body"]
        assert outbound.payload["options"] == content["options"]
        assert db.get(Customer, c.customer_id).last_inbound_at is None
        assert not db.get(Customer, c.customer_id).suppressed
        definition = CATALOGUE["nodes"][target]
        if target in ["chat.ack", "callback.ack", "enquiry.ack"] or definition.get("handover"):
            assert c.state == "human"
            lead = db.scalar(select(Lead).where(Lead.conversation_id == c.id))
            assert lead and lead.product == product
            assert lead.answers == c.answers
        elif target == "stop" or definition.get("opt_out"):
            assert c.state == "stopped"


def test_interactive_payload_limits_and_all_media_exists():
    from backend.app.config import ROOT

    assert len(CATALOGUE["campaigns"]) == 21
    for d in CATALOGUE["campaigns"].values():
        for content in d["languages"].values():
            assert 2 <= len(content["options"]) <= 3
            if content.get("header_format") != "NONE":
                assert (ROOT / content["media_path"]).exists()
    for definition in CATALOGUE["nodes"].values():
        for content in definition["languages"].values():
            assert len(content["body"]) <= 1024
            assert len(content["options"]) <= (10 if content["kind"] == "List" else 3)
            assert all(
                len(o["label"]) <= (24 if content["kind"] == "List" else 20) for o in content["options"]
            )


def test_public_auth_csrf_and_webhook(client):
    with TestClient(app) as anonymous:
        assert anonymous.get("/api/settings").status_code == 401
        assert anonymous.get("/api/catalogue").status_code == 401
        assert (
            anonymous.get(
                "/webhooks/monyfriend",
                params={"hub.mode": "subscribe", "hub.verify_token": "test-verify", "hub.challenge": "123"},
            ).text
            == "123"
        )
        assert (
            anonymous.get(
                "/webhooks/monyfriend",
                params={"hub.mode": "subscribe", "hub.verify_token": "bad", "hub.challenge": "123"},
            ).status_code
            == 403
        )
    assert (
        client.post(
            "/api/test-lab", headers={"X-CSRF-Token": ""}, json={"campaign_key": "home_loan"}
        ).status_code
        == 403
    )
    payload = json.dumps({"object": "whatsapp_business_account", "entry": []}, separators=(",", ":")).encode()
    signature = "sha256=" + hmac.new(b"test-secret", payload, hashlib.sha256).hexdigest()
    assert (
        client.post(
            "/webhooks/monyfriend", content=payload, headers={"X-Hub-Signature-256": "bad"}
        ).status_code
        == 403
    )
    for _ in range(2):
        assert (
            client.post(
                "/webhooks/monyfriend", content=payload, headers={"X-Hub-Signature-256": signature}
            ).status_code
            == 200
        )
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(WebhookEvent)) == 1
        assert db.scalar(select(func.count()).select_from(Job).where(Job.kind == "webhook")) == 1


def test_duplicate_and_stale_reply_dont_advance():
    with SessionLocal() as db:
        c = lab(db, "personal_loan")
        event = choose(db, c)
        version = c.version
        inbound(db, event, mode="simulation", conversation_id=c.id)
        stale = {**event, "id": "different-delivery"}
        inbound(db, stale, mode="simulation", conversation_id=c.id)
        assert c.version == version
        assert c.node == "personal.amount"


def test_live_stop_suppresses_and_cancels():
    with SessionLocal() as db:
        c = lab(db, "home_loan")
        c.mode = "live"
        customer = db.get(Customer, c.customer_id)
        choose(db, c)
        event = {
            "id": "optout",
            "from": customer.phone.lstrip("+"),
            "timestamp": str(int(time.time())),
            "type": "text",
            "text": {"body": "STOP"},
        }
        inbound(db, event, conversation_id=c.id)
        db.flush()
        assert c.state == "stopped" and customer.suppressed
        messages = db.scalars(select(Message).where(Message.direction == "outbound")).all()
        assert messages[0].state == "cancelled"
        assert messages[-1].payload["allow_optout"]


def workbook_bytes(rows):
    b = Workbook()
    s = b.active
    s.title = "Recipients"
    s.append(["name", "phone", "language"])
    for row in rows:
        s.append(row[:3])
    stream = io.BytesIO()
    b.save(stream)
    return stream.getvalue()


def import_batch(client, rows):
    response = client.post(
        "/api/imports",
        files={
            "file": (
                "audience.xlsx",
                workbook_bytes(rows),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert response.status_code == 200, response.text
    id = response.json()["id"]
    assert run_once()
    response = client.post(
        "/api/imports/" + id + "/validate",
        json={
            "worksheet": "Recipients",
            "columns": {
                f: i
                for i, f in enumerate(
                    [
                        "name",
                        "phone",
                        "language",
                    ]
                )
            },
        },
    )
    assert response.status_code == 200, response.text
    assert run_once()
    return id


def test_upload_preview_and_idempotent_launch(client):
    rows = [
        ["English", "+919876543210", "en", "yes", "both", "2026-01-01", "form/1"],
        ["Hindi", "+919876543211", "hi", "yes", "both", "2026-01-01", "form/2"],
        ["Duplicate", "9876543210", "en", "yes", "both", "2026-01-01", "form/1"],
        ["Invalid", "123", "hi", "yes", "both", "2026-01-01", "form/3"],
        ["Default language", "+919876543212", ""],
    ]
    batch = import_batch(client, rows)
    d = client.get("/api/imports/" + batch).json()
    assert d["status"] == "ready", d
    assert d["summary"]["duplicates"] == 1 and d["summary"]["invalid"] == 1
    request = {"batch_id": batch, "campaign_key": "home_loan", "mode": "simulation"}
    preview = client.post("/api/campaigns/preview", json=request).json()
    assert preview["eligible"] == 3 and preview["excluded_count"] == 2, preview
    launch = {**request, "preview_hash": preview["preview_hash"], "launch_key": "test-launch-key"}
    assert client.post("/api/campaigns", json=launch).status_code == 400
    launch["accept_exclusions"] = True
    a = client.post("/api/campaigns", json=launch)
    assert a.status_code == 200, a.text
    b = client.post("/api/campaigns", json=launch)
    assert b.json()["id"] == a.json()["id"] and b.json()["reused"]
    while run_once():
        pass
    convs = client.get("/api/conversations").json()
    assert convs == []  # Unanswered openings remain outside the inbox.
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Conversation)) == 3
    assert len(client.get("/api/catalogue").json()["bindings"]) == 34
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Recipient)) == 3
        assert all(m.state == "simulated" for m in db.scalars(select(Message)))
        assert all(
            c.last_campaign_at is None and c.last_inbound_at is None for c in db.scalars(select(Customer))
        )
    file = client.get("/api/import-template.xlsx")
    assert file.status_code == 200
    assert load_workbook(io.BytesIO(file.content)).active["B2"].number_format == "@"


def test_three_column_import_language_validation_and_optout_reimport(client):
    with SessionLocal() as db:
        db.add(Customer(phone="+919876543210", name="Stopped", suppressed=True))
        db.commit()
    batch = import_batch(
        client,
        [
            ["Stopped", "+919876543210", "en", "yes", "both", "2026-01-01", "form/1"],
            ["Insurance only", "+919876543211", "hi", "yes", "insurance", "2026-01-01", "form/2"],
            ["Unsupported language", "+919876543212", "fr"],
        ],
    )
    result = client.post(
        "/api/campaigns/preview", json={"batch_id": batch, "campaign_key": "home_loan", "mode": "simulation"}
    ).json()
    assert result["eligible"] == 1
    assert any(r["reason"] == "Opted out" for r in result["excluded"])
    assert any("Language" in r["reason"] for r in result["excluded"])
    result = client.post(
        "/api/campaigns/preview",
        json={"batch_id": batch, "campaign_key": "health_insurance", "mode": "simulation"},
    ).json()
    assert result["eligible"] == 1


def test_customer_search_by_partial_name_and_formatted_phone(client):
    with SessionLocal() as db:
        db.add_all([
            Customer(name="Asha Patel", phone="+919876543210"),
            Customer(name="Asha_Patel", phone="+919876543211"),
        ])
        db.commit()

    def search(term):
        response = client.get("/api/customers", params={"q": term})
        assert response.status_code == 200
        return {row["phone"] for row in response.json()}

    assert search("  aShA  ") == {"+919876543210", "+919876543211"}
    assert search("asha_") == {"+919876543211"}
    assert search("+91 (98765) 43210") == {"+919876543210"}
    assert search("543211") == {"+919876543211"}
    assert search("unmatched") == set()


def test_agent_expired_window_and_executive_access(client):
    id = client.post("/api/test-lab", json={"campaign_key": "home_loan"}).json()["conversation_id"]
    with SessionLocal() as db:
        c = db.get(Conversation, id)
        c.mode = "live"
        db.get(Customer, c.customer_id).last_inbound_at = now() - timedelta(hours=25)
        db.add(
            User(
                id="exec",
                name="Executive",
                email="exec@example.test",
                password_hash=password_hash("executive-password"),
                role="executive",
            )
        )
        db.commit()
    assert client.post("/api/conversations/" + id + "/reply", json={"body": "Hello"}).status_code == 409
    with TestClient(app) as executive:
        r = executive.post(
            "/api/auth/login", json={"email": "exec@example.test", "password": "executive-password"}
        )
        executive.headers["X-CSRF-Token"] = r.json()["csrf"]
        assert executive.get("/api/conversations/" + id).status_code == 403
        assert executive.get("/api/settings").status_code == 403
        assert executive.get("/api/imports").status_code == 403
        assert executive.get("/api/customers", params={"q": "test"}).status_code == 403
        assert executive.get("/api/conversations").json() == []


def test_lab_api_and_handover(client):
    for key in CATALOGUE["campaigns"]:
        for lang in CATALOGUE["campaigns"][key]["languages"]:
            response = client.post("/api/test-lab", json={"campaign_key": key, "language": lang})
            assert response.status_code == 200, response.text
            id = response.json()["conversation_id"]
            for _ in range(12):
                c = client.get("/api/conversations/" + id).json()
                if c["state"] == "human":
                    break
                choice = c["choices"][0]
                r = client.post(
                    "/api/conversations/" + id + "/simulate",
                    json={"choice_id": choice["id"], "text": choice["label"]},
                )
                assert r.status_code == 200, r.text
            else:
                pytest.fail("Flow failed to reach human handover: " + key + " " + lang)
    while run_once():
        pass
    assert len(client.get("/api/leads").json()) == 34


def test_status_order_and_ambiguous_send(monkeypatch):
    with SessionLocal() as db:
        c = lab(db, "home_loan")
        c.mode = "live"
        customer = db.get(Customer, c.customer_id)
        customer.last_inbound_at = now()
        choose(db, c)
        message = db.scalar(select(Message).where(Message.direction == "outbound"))
        db.commit()
        settings.whatsapp_send_enabled = True

        def uncertain(self, payload):
            raise ProviderError("Unknown send result", ambiguous=True)

        monkeypatch.setattr(WhatsApp, "send", uncertain)
        send_message(db, message.id)
        db.commit()
        assert message.state == "uncertain" and message.attempts == 1
        send_message(db, message.id)
        assert message.attempts == 1
        message.provider_id = "wamid.test"
        message.state = "submitted"
        db.add_all(
            [
                DeliveryEvent(id="read", provider_id="wamid.test", status="read", timestamp=now(), error=""),
                DeliveryEvent(
                    id="sent",
                    provider_id="wamid.test",
                    status="sent",
                    timestamp=now() + timedelta(seconds=1),
                    error="",
                ),
            ]
        )
        db.flush()
        apply_delivery(db, message)
        assert message.state == "read"


def test_recovery_never_resends_uncertain_intent():
    with SessionLocal() as db:
        c = lab(db, "home_loan")
        choose(db, c)
        message = db.scalar(select(Message).where(Message.direction == "outbound"))
        message.state = "sending"
        job = db.scalar(select(Job).where(Job.kind == "send"))
        job.state = "processing"
        job.claimed_at = now() - timedelta(minutes=4)
        recover(db)
        assert message.state == "uncertain" and job.state == "done"


def test_2000_recipient_campaign(client):
    rows = [
        [
            "Load test " + str(i),
            "+9198" + str(i).zfill(8),
            "hi" if i % 2 else "en",
            "yes",
            "both",
            "2026-01-01",
            "load-test-opt-in",
        ]
        for i in range(2000)
    ]
    start = time.monotonic()
    batch = import_batch(client, rows)
    request = {"batch_id": batch, "campaign_key": "vehicle_loan", "mode": "simulation"}
    preview = client.post("/api/campaigns/preview", json=request).json()
    assert preview["eligible"] == 2000, preview["eligible"]
    response = client.post(
        "/api/campaigns",
        json={**request, "preview_hash": preview["preview_hash"], "launch_key": "load-test-2000"},
    )
    assert response.status_code == 200, response.text
    processed = 0
    while run_once():
        processed += 1
    with SessionLocal() as db:
        assert (
            db.scalar(select(func.count()).select_from(Recipient).where(Recipient.state == "simulated"))
            == 2000
        )
        assert (
            db.scalar(select(func.count()).select_from(Message).where(Message.state == "simulated")) == 2000
        )
    print(
        "\n2000-recipient local simulation: %.2fs, %d durable jobs, zero Meta sends"
        % (time.monotonic() - start, processed)
    )


def test_live_submission_is_not_delivery_and_window_gate(monkeypatch):
    from backend.app.campaigns import readiness
    from backend.app.worker import prepare_opening

    with SessionLocal() as db:
        customer = Customer(phone="+919876543210", name="Test recipient")
        db.add(customer)
        db.flush()
        user = db.get(User, "test-admin")
        batch = ImportBatch(filename="test.xlsx", path="not-used", user_id=user.id, status="ready")
        db.add(batch)
        db.flush()
        binding = db.scalar(
            select(TemplateBinding).where(
                TemplateBinding.campaign_key == "personal_loan", TemplateBinding.language == "en"
            )
        )
        if binding is None:
            content = CATALOGUE["campaigns"]["personal_loan"]["languages"]["en"]
            binding = TemplateBinding(
                campaign_key="personal_loan",
                language="en",
                template_name=content["template_name"],
                meta_language=content["meta_language"],
            )
            db.add(binding)
        binding.status = "APPROVED"
        binding.match_error = ""
        binding.media_id = "test-media"
        binding.checked_at = now()
        campaign = Campaign(
            user_id=user.id,
            batch_id=batch.id,
            launch_key="live-mock-test",
            title="Home",
            campaign_key="personal_loan",
            mode="live",
            snapshot={
                **copy.deepcopy(CATALOGUE),
                "bindings": {
                    "en": {
                        "template_name": binding.template_name,
                        "meta_language": binding.meta_language,
                        "media_id": binding.media_id,
                    }
                },
            },
        )
        db.add(campaign)
        db.flush()
        recipient = Recipient(campaign_id=campaign.id, customer_id=customer.id, language="en")
        db.add(recipient)
        db.flush()
        settings.whatsapp_send_enabled = True
        assert not readiness(db, "personal_loan", "en", "live")
        prepare_opening(db, recipient.id)
        db.flush()
        message = db.scalar(select(Message).where(Message.recipient_id == recipient.id))
        sends = []

        def mock_send(self, payload):
            sends.append(payload)
            return "wamid.live-mock"

        monkeypatch.setattr(WhatsApp, "send", mock_send)
        send_message(db, message.id)
        db.commit()
        assert message.state == "submitted" and recipient.state == "submitted"
        assert customer.last_campaign_at and not customer.last_inbound_at
        assert (
            len(sends) == 1
            and sends[0]["template"]["components"][0]["parameters"][0]["image"]["id"] == "test-media"
        )
        conversation = db.get(Conversation, message.conversation_id)
        choose(db, conversation)
        followup = db.scalar(
            select(Message).where(Message.kind == "interactive", Message.direction == "outbound")
        )
        db.flush()
        customer.last_inbound_at = now() - timedelta(hours=25)
        send_message(db, followup.id)
        assert followup.state == "held" and len(sends) == 1


def test_paused_send_wait_does_not_consume_retry_budget(client):
    with SessionLocal() as db:
        c = lab(db, "home_loan")
        c.mode = "live"
        customer = db.get(Customer, c.customer_id)
        customer.last_inbound_at = now()
        choose(db, c)
        store_setting(db, "global_pause", True)
        settings.whatsapp_send_enabled = True
        db.commit()
    assert run_once()
    with SessionLocal() as db:
        job = db.scalar(select(Job).where(Job.kind == "send"))
        assert job.state == "queued" and job.attempts == 0


def test_signed_inbound_job_and_delivery_reconciliation(client):
    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": settings.whatsapp_waba_id,
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "metadata": {"phone_number_id": settings.whatsapp_phone_number_id},
                            "messages": [
                                {
                                    "id": "wamid.inbound-test",
                                    "from": "919876543210",
                                    "timestamp": str(int(time.time())),
                                    "type": "text",
                                    "text": {"body": "TEAM"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }
    raw = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(b"test-secret", raw, hashlib.sha256).hexdigest()
    assert (
        client.post(
            "/webhooks/monyfriend", content=raw, headers={"X-Hub-Signature-256": signature}
        ).status_code
        == 200
    )
    assert run_once()
    with SessionLocal() as db:
        customer = db.scalar(select(Customer).where(Customer.phone == "+919876543210"))
        assert customer.last_inbound_at and not customer.last_campaign_at
        assert db.scalar(select(Conversation)).node == "contact"
        assert db.scalar(select(Message).where(Message.direction == "inbound")).state == "received"


def test_stop_at_each_nonterminal_node_and_help_resume():
    contexts = {(key, language, path[:-1]) for key, language, path, *_ in EDGES}
    with SessionLocal() as db:
        for key, language, path in contexts:
            c = lab(db, key, language)
            for index in path:
                choose(db, c, index)
            if c.state != "awaiting_reply":
                continue
            customer = db.get(Customer, c.customer_id)
            inbound(
                db,
                {
                    "id": "stop." + secrets.token_hex(16),
                    "from": customer.phone.lstrip("+"),
                    "timestamp": str(int(time.time())),
                    "type": "text",
                    "text": {"body": "STOP"},
                },
                mode="simulation",
                conversation_id=c.id,
            )
            assert c.state == "stopped" and not customer.suppressed
        c = lab(db, "personal_loan")
        customer = db.get(Customer, c.customer_id)
        inbound(
            db,
            {
                "id": "unknown",
                "from": customer.phone.lstrip("+"),
                "timestamp": str(int(time.time())),
                "type": "text",
                "text": {"body": "?"},
            },
            mode="simulation",
            conversation_id=c.id,
        )
        assert c.node == "help"
        # The catalogue's Continue option resumes the previous opening prompt.
        option = next(i for i, o in enumerate(node_content(c)["options"]) if o["next"] == "$resume")
        choose(db, c, option)
        assert c.node == "opening"


def test_internal_testing_only_bypasses_frequency():
    from backend.app.campaigns import audience
    from backend.app.models import ImportRow

    with SessionLocal() as db:
        customer = Customer(phone="+12025550101", name="Internal test", last_campaign_at=now())
        other = Customer(phone="+12025550102", name="Not designated")
        db.add_all([customer, other])
        db.flush()
        batch = ImportBatch(filename="test.xlsx", path="unused", user_id="test-admin", status="ready")
        db.add(batch)
        db.flush()
        for c in [customer, other]:
            db.add(
                ImportRow(
                    batch_id=batch.id,
                    customer_id=c.id,
                    row_number=2 if c == customer else 3,
                    phone=c.phone,
                    language="en",
                )
            )
        store_setting(db, "test_recipient_phones", [customer.phone])
        store_setting(db, "sending_enabled", True)
        content = CATALOGUE["campaigns"]["home_loan"]["languages"]["en"]
        db.add(
            TemplateBinding(
                campaign_key="home_loan",
                language="en",
                template_name=content["template_name"],
                meta_language="en",
                status="APPROVED",
                media_id="test",
                match_error="",
                checked_at=now(),
            )
        )
        db.flush()
        normal = audience(db, batch.id, "home_loan", mode="live")
        assert normal["eligible"] == 1 and any("within 1 day" in r["reason"] for r in normal["excluded"])
        testing = audience(db, batch.id, "home_loan", mode="live", test_campaign=True)
        assert testing["eligible"] == 1 and testing["included"][0]["phone"] == customer.phone
        assert any("internal test recipient" in r["reason"] for r in testing["excluded"])
        customer.suppressed = True
        assert audience(db, batch.id, "home_loan", mode="live", test_campaign=True)["eligible"] == 0


def test_prepared_recipient_stop_clears_campaign_queue(monkeypatch):
    from backend.app.worker import prepare_opening

    with SessionLocal() as db:
        customer = Customer(phone="+12025550101", name="Prepared test")
        db.add(customer)
        db.flush()
        batch = ImportBatch(filename="test.xlsx", path="unused", user_id="test-admin", status="ready")
        db.add(batch)
        db.flush()
        content = CATALOGUE["campaigns"]["home_loan"]["languages"]["en"]
        binding = TemplateBinding(
            campaign_key="home_loan",
            language="en",
            template_name=content["template_name"],
            meta_language="en",
            status="APPROVED",
            media_id="test",
            match_error="",
            checked_at=now(),
        )
        db.add(binding)
        campaign = Campaign(
            user_id="test-admin",
            batch_id=batch.id,
            launch_key="prepared-stop-test",
            title="Home",
            campaign_key="home_loan",
            mode="live",
            snapshot={
                **copy.deepcopy(CATALOGUE),
                "bindings": {
                    "en": {
                        "template_name": content["template_name"],
                        "meta_language": "en",
                        "media_id": "test",
                    }
                },
            },
        )
        db.add(campaign)
        db.flush()
        recipient = Recipient(campaign_id=campaign.id, customer_id=customer.id, language="en")
        db.add(recipient)
        db.flush()
        settings.whatsapp_send_enabled = True
        prepare_opening(db, recipient.id)
        db.flush()
        assert recipient.state == "prepared"
        c = db.scalar(select(Conversation))
        inbound(
            db,
            {
                "id": "stop-prepared",
                "from": customer.phone.lstrip("+"),
                "timestamp": str(int(time.time())),
                "type": "text",
                "text": {"body": "STOP"},
            },
            conversation_id=c.id,
        )
        assert recipient.state == "skipped" and c.state == "stopped"
        assert db.scalar(select(Message).where(Message.kind == "template")).state == "cancelled"


def test_interrupted_queued_job_send_intent_is_uncertain():
    with SessionLocal() as db:
        c = lab(db, "home_loan")
        choose(db, c)
        message = db.scalar(select(Message).where(Message.direction == "outbound"))
        message.state = "sending"
        send_message(db, message.id)
        assert message.state == "uncertain"


def test_red_quality_is_informational_and_never_pauses_campaigns(monkeypatch, client):
    from backend.app.health import refresh_phone_health

    with SessionLocal() as db:
        batch = ImportBatch(filename="test.xlsx", path="unused", user_id="test-admin", status="ready")
        db.add(batch)
        db.flush()
        for mode in ["live", "simulation"]:
            db.add(
                Campaign(
                    user_id="test-admin",
                    batch_id=batch.id,
                    launch_key="quality-" + mode,
                    title="Test",
                    campaign_key="home_loan",
                    mode=mode,
                    snapshot=copy.deepcopy(CATALOGUE),
                )
            )
        db.flush()
        monkeypatch.setattr(
            WhatsApp,
            "request",
            lambda *args, **kwargs: {
                "quality_rating": "RED",
                "display_phone_number": "test0219",
                "verified_name": "Test",
            },
        )
        health = refresh_phone_health(db)
        db.commit()
        assert health["rating"] == "RED"
        campaigns = db.scalars(select(Campaign)).all()
        assert next(c for c in campaigns if c.mode == "live").state == "running"
        assert next(c for c in campaigns if c.mode == "simulation").state == "running"
    assert client.post("/api/test-lab", json={"campaign_key": "home_loan"}).status_code == 200
    from backend.app.campaigns import readiness

    with SessionLocal() as db:
        assert readiness(db, "home_loan", "en", "simulation") == ""


def test_quality_check_failure_and_stale_data_do_not_gate_live_sending(monkeypatch):
    from backend.app.health import refresh_phone_health

    with SessionLocal() as db:
        store_setting(
            db,
            "phone_health",
            {
                "phone_id": settings.whatsapp_phone_number_id,
                "rating": "GREEN",
                "checked_at": (now() - timedelta(minutes=6)).isoformat(),
                "error": "",
            },
        )
        from backend.app.campaigns import readiness

        store_setting(db, "sending_enabled", True)
        from backend.app.catalogue import seed

        seed(db)
        binding = db.scalar(
            select(TemplateBinding).where(
                TemplateBinding.campaign_key == "home_loan", TemplateBinding.language == "en"
            )
        )
        binding.status, binding.checked_at, binding.media_id = "APPROVED", now(), "test-media"
        db.flush()
        assert readiness(db, "home_loan", "en", "live") == ""

        def fail(*args, **kwargs):
            raise ProviderError("Quality API unavailable")

        monkeypatch.setattr(WhatsApp, "request", fail)
        refresh_phone_health(db)
        db.flush()
        assert readiness(db, "home_loan", "en", "live") == ""
        assert setting_value(db, "phone_health")["error"] == "Quality API unavailable"


def test_blank_import_template_is_only_three_columns(client):
    book = load_workbook(io.BytesIO(client.get("/api/import-template.xlsx").content))
    assert book.sheetnames == ["Recipients"]
    assert [c.value for c in book.active[1]] == ["name", "phone", "language"]
    assert book.active.max_column == 3
    book.close()


def test_removed_import_mapping_fields_are_rejected(client):
    response = client.post(
        "/api/imports",
        files={
            "file": (
                "simple.xlsx",
                workbook_bytes([["A", "+919876543210", "en"]]),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    batch = response.json()["id"]
    assert run_once()
    r = client.post(
        "/api/imports/" + batch + "/validate",
        json={"worksheet": "Recipients", "columns": {"phone": 1, "consent": 3}},
    )
    assert r.status_code == 400
    r = client.post(
        "/api/imports/" + batch + "/validate",
        json={"worksheet": "Recipients", "columns": {"phone": 1}, "consent_attestation": True},
    )
    assert r.status_code == 422


def test_campaign_preview_defaults_to_live():
    from backend.app.api import Preview

    assert Preview(batch_id="batch", campaign_key="personal_loan").mode == "live"
