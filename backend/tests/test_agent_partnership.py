import copy
import secrets
import time
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from backend.app.campaigns import exclusion, readiness
from backend.app.catalogue import CATALOGUE, seed
from backend.app.config import ROOT, settings
from backend.app.db import SessionLocal, now
from backend.app.flows import action_id, inbound, node_content, process_webhook
from backend.app.models import (
    Campaign,
    Conversation,
    Customer,
    ImportBatch,
    Lead,
    Message,
    Recipient,
    TemplateBinding,
)
from backend.app.whatsapp import WhatsApp, validate_template
from backend.app.worker import prepare_opening, send_message

KEY = "agent_partnership"


def conversation(db, language="en", mode="simulation"):
    customer = Customer(phone="+12025550101", name="Agent", language=language)
    db.add(customer)
    db.flush()
    c = Conversation(
        customer_id=customer.id,
        language=language,
        mode=mode,
        product=KEY,
        flow_snapshot={**copy.deepcopy(CATALOGUE), "source_campaign": KEY},
    )
    db.add(c)
    db.flush()
    return c


def reply(db, c, index=None, text=None):
    event = {
        "id": "wamid.test." + secrets.token_hex(12),
        "from": db.get(Customer, c.customer_id).phone.lstrip("+"),
        "timestamp": str(int(time.time())),
        "type": "text",
        "text": {"body": text or ""},
    }
    if index is not None:
        event.update(
            type="button",
            button={"text": node_content(c)["options"][index]["label"], "payload": action_id(c, index)},
        )
    if c.mode == "live":
        process_webhook(
            db,
            {
                "entry": [
                    {
                        "id": settings.whatsapp_waba_id,
                        "changes": [
                            {
                                "value": {
                                    "metadata": {"phone_number_id": settings.whatsapp_phone_number_id},
                                    "messages": [event],
                                }
                            }
                        ],
                    }
                ]
            },
        )
    else:
        inbound(db, event, mode=c.mode, conversation_id=c.id)
    db.flush()
    return event


@pytest.mark.parametrize("language", ["en", "hi"])
@pytest.mark.parametrize(
    "path,target,preference,category",
    [
        ([0, 0], "agent.partnership.callback.ack", "telephone", None),
        ([0, 1], "agent.partnership.chat.ack", "chat", None),
        ([1, 0], "agent.client.ack", "chat", 0),
        ([1, 1], "agent.client.ack", "chat", 1),
        ([2], "agent.callback.ack", "telephone", None),
    ],
)
def test_live_agent_branches_save_one_lead_and_stop_automation(language, path, target, preference, category):
    with SessionLocal() as db:
        c = conversation(db, language, mode="live")
        first_label = node_content(c)["options"][path[0]]["label"]
        for index in path:
            event = reply(db, c, index)
        assert (c.node, c.state, c.product) == (target, "human", KEY)
        lead = db.scalar(select(Lead).where(Lead.conversation_id == c.id))
        assert lead.contact_preference == preference
        assert lead.status == ("Callback Required" if preference == "telephone" else "New Lead")
        assert lead.answers["agent_request"] == first_label
        if category is not None:
            assert (
                lead.answers["referral_category"]
                == CATALOGUE["nodes"]["agent.client"]["languages"][language]["options"][category]["label"]
            )
        final = db.scalar(
            select(Message).where(Message.direction == "outbound").order_by(Message.created_at.desc())
        )
        assert final.body == CATALOGUE["nodes"][target]["languages"][language]["body"]
        assert final.kind == "text" and final.payload["wire"]["type"] == "text"
        assert not any(
            "image" in m.payload["wire"]
            for m in db.scalars(select(Message).where(Message.direction == "outbound"))
        )
        before = db.scalar(select(func.count()).select_from(Message))
        process_webhook(
            db,
            {
                "entry": [
                    {
                        "id": settings.whatsapp_waba_id,
                        "changes": [
                            {
                                "value": {
                                    "metadata": {"phone_number_id": settings.whatsapp_phone_number_id},
                                    "messages": [event],
                                }
                            }
                        ],
                    }
                ]
            },
        )
        assert db.scalar(select(func.count()).select_from(Message)) == before
        reply(db, c, text="Please discuss terms with me")
        assert db.scalar(
            select(func.count()).select_from(Message).where(Message.direction == "outbound")
        ) == len(path)
        assert db.scalar(select(func.count()).select_from(Lead)) == 1


@pytest.mark.parametrize("language", ["en", "hi"])
@pytest.mark.parametrize("path", [[], [0], [1], [2]])
def test_agent_stop_is_global_even_after_handover(language, path):
    with SessionLocal() as db:
        c = conversation(db, language, mode="live")
        for index in path:
            reply(db, c, index)
        reply(db, c, text="STOP")
        customer = db.get(Customer, c.customer_id)
        assert c.state == "stopped" and c.node == "agent.stop"
        assert customer.suppressed and exclusion(db, customer) == "Opted out"
        acknowledgement = db.scalar(
            select(Message).where(Message.direction == "outbound").order_by(Message.created_at.desc())
        )
        assert acknowledgement.body == CATALOGUE["nodes"]["agent.stop"]["languages"][language]["body"]
        assert acknowledgement.payload["allow_optout"]
        assert all(
            m.state == "cancelled"
            for m in db.scalars(
                select(Message).where(Message.direction == "outbound", Message.id != acknowledgement.id)
            )
        )


def template_record(lang):
    expected = CATALOGUE["campaigns"][KEY]["languages"][lang]
    return {
        "name": expected["template_name"],
        "language": lang,
        "status": "APPROVED",
        "category": "MARKETING",
        "components": [
            {"type": "HEADER", "format": "IMAGE"},
            {"type": "BODY", "text": expected["body"]},
            {"type": "FOOTER", "text": expected["footer"]},
            {
                "type": "BUTTONS",
                "buttons": [{"type": "QUICK_REPLY", "text": o["label"]} for o in expected["options"]],
            },
        ],
    }


def test_agent_sync_does_not_assume_hindi_approval(client, monkeypatch):
    monkeypatch.setattr(WhatsApp, "templates", lambda self: [template_record("en")])
    assert client.post("/api/templates/sync").status_code == 200
    bindings = [b for b in client.get("/api/catalogue").json()["bindings"] if b["campaign_key"] == KEY]
    assert len(bindings) == 2
    en, hi = ({b["language"]: b for b in bindings}[lang] for lang in ["en", "hi"])
    assert en["status"] == "APPROVED" and not en["match_error"]
    assert hi["status"] == "NOT_FOUND" and hi["match_error"]
    record = template_record("en")
    record["components"][-1]["buttons"].reverse()
    assert validate_template(record, CATALOGUE["campaigns"][KEY]["languages"]["en"])


@pytest.mark.parametrize("language", ["en", "hi"])
def test_agent_opening_uses_image_template_payload_and_followups_require_window(monkeypatch, language):
    with SessionLocal() as db:
        seed(db)
        c = conversation(db, language)
        customer = db.get(Customer, c.customer_id)
        db.delete(c)
        db.flush()
        batch = ImportBatch(filename="agents.xlsx", path="not-used", user_id="test-admin", status="ready")
        db.add(batch)
        db.flush()
        binding = db.scalar(
            select(TemplateBinding).where(
                TemplateBinding.campaign_key == KEY, TemplateBinding.language == language
            )
        )
        settings.whatsapp_send_enabled = True
        assert "Template" in readiness(db, KEY, language, "live")
        binding.status, binding.checked_at, binding.media_id = "APPROVED", now(), "agent-media"
        assert readiness(db, KEY, language, "live") == ""
        campaign = Campaign(
            user_id="test-admin",
            batch_id=batch.id,
            launch_key="agent-live-test",
            title="Agent",
            campaign_key=KEY,
            mode="live",
            snapshot={
                **copy.deepcopy(CATALOGUE),
                "bindings": {
                    language: {
                        "template_name": binding.template_name,
                        "meta_language": language,
                        "media_id": binding.media_id,
                    }
                },
            },
        )
        db.add(campaign)
        db.flush()
        recipient = Recipient(campaign_id=campaign.id, customer_id=customer.id, language=language)
        db.add(recipient)
        db.flush()
        prepare_opening(db, recipient.id)
        db.flush()
        message = db.scalar(select(Message).where(Message.recipient_id == recipient.id))
        wire = message.payload["wire"]
        assert (
            wire["type"] == "template" and wire["template"]["name"] == "monyfriend_agent_partnership_intro_v1"
        )
        assert wire["template"]["language"]["code"] == language
        components = wire["template"]["components"]
        assert components[0]["parameters"][0]["image"]["id"] == "agent-media"
        c = db.get(Conversation, message.conversation_id)
        assert c.product == KEY
        assert [b["parameters"][0]["payload"] for b in components[1:]] == [action_id(c, i) for i in range(3)]
        sends = []
        monkeypatch.setattr(
            WhatsApp, "send", lambda self, payload: sends.append(payload) or "wamid.agent-mock"
        )
        send_message(db, message.id)
        assert message.state == "submitted" and len(sends) == 1
        reply(db, c, 0)
        followup = db.scalar(
            select(Message).where(Message.kind == "interactive", Message.direction == "outbound")
        )
        assert followup.payload["wire"]["type"] == "interactive"
        customer.last_inbound_at = now() - timedelta(hours=25)
        send_message(db, followup.id)
        assert followup.state == "held" and len(sends) == 1


def test_agent_language_switch_at_opening_and_prepared_media(client):
    id = client.post("/api/test-lab", json={"campaign_key": KEY}).json()["conversation_id"]
    with SessionLocal() as db:
        c = db.get(Conversation, id)
        reply(db, c, text="Hindi")
        assert c.node == "opening" and c.language == "hi"
        reply(db, c, 2)
        assert c.state == "human"
    for lang in ["en", "hi"]:
        assert client.get("/media/" + KEY + "/" + lang).status_code == 200
        assert (ROOT / CATALOGUE["campaigns"][KEY]["languages"][lang]["media_path"]).exists()
