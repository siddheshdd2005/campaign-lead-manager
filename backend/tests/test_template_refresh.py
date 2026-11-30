import copy
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from backend.app import template_refresh as refresh
from backend.app.catalogue import CATALOGUE
from backend.app.config import settings
from backend.app.db import SessionLocal, now
from backend.app.models import Campaign, Conversation, Customer, ImportBatch, Job, Message, Recipient, TemplateBinding
from backend.app.security import setting_value, store_setting
from backend.app.whatsapp import ProviderError, WhatsApp
from backend.app.worker import prepare_opening, run_once


@pytest.fixture
def campaign(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_send_enabled", True)
    monkeypatch.setattr(WhatsApp, "send", lambda *a, **k: pytest.fail("Unexpected live send"))
    monkeypatch.setattr(WhatsApp, "templates", lambda *a, **k: pytest.fail("Unexpected Meta request"))
    content = CATALOGUE["campaigns"]["personal_loan"]["languages"]["en"]
    with SessionLocal() as db:
        batch = ImportBatch(filename="test.xlsx", path="", user_id="test-admin", status="ready")
        customer = Customer(phone="+919999999999", language="en")
        db.add_all([batch, customer])
        db.flush()
        binding = TemplateBinding(
            campaign_key="personal_loan", language="en", template_name=content["template_name"],
            meta_language=content["meta_language"], media_id="test-media", status="APPROVED",
            match_error="", checked_at=now() - timedelta(hours=2),
        )
        db.add(binding)
        item = Campaign(
            user_id="test-admin", batch_id=batch.id, launch_key="template-refresh-test",
            title="Home loan", campaign_key="personal_loan", mode="live",
            snapshot={**copy.deepcopy(CATALOGUE), "bindings": {"en": {
                "template_name": binding.template_name, "meta_language": binding.meta_language,
                "media_id": binding.media_id,
            }}},
        )
        db.add(item)
        db.flush()
        recipient = Recipient(campaign_id=item.id, customer_id=customer.id, language="en")
        db.add(recipient)
        db.flush()
        job = Job(dedupe_key="test-opening", kind="opening", payload={"recipient_id": recipient.id})
        db.add(job)
        db.commit()
        result = dict(campaign=item.id, binding=binding.id, recipient=recipient.id, job=job.id, customer=customer.id)
    return result


def record():
    content = CATALOGUE["campaigns"]["personal_loan"]["languages"]["en"]
    return {
        "name": content["template_name"], "language": content["meta_language"],
        "status": "APPROVED", "category": "MARKETING", "components": [
            {"type": "HEADER", "format": "IMAGE"},
            {"type": "BODY", "text": content["body"]},
            {"type": "FOOTER", "text": content["footer"]},
            {"type": "BUTTONS", "buttons": [
                {"type": "QUICK_REPLY", "text": option["label"]} for option in content["options"]
            ]},
        ],
    }


def due(job_id):
    with SessionLocal() as db:
        db.get(Job, job_id).available_at = now() - timedelta(seconds=1)
        db.commit()


def test_stale_approval_refreshes_and_prepares_without_sending(campaign, monkeypatch):
    calls = []
    monkeypatch.setattr(WhatsApp, "templates", lambda self: calls.append(True) or [record()])
    assert run_once()
    with SessionLocal() as db:
        assert db.get(Recipient, campaign["recipient"]).state == "prepared"
        assert db.get(Job, campaign["job"]).state == "done"
        assert db.get(TemplateBinding, campaign["binding"]).checked_at > now() - timedelta(minutes=1)
        assert db.scalar(select(func.count()).select_from(Message)) == 1
    assert len(calls) == 1


def test_refresh_failure_holds_and_shared_backoff_survives_rollback(campaign, monkeypatch):
    calls = []
    def failed(self):
        calls.append(True)
        raise ProviderError("test network failure")
    monkeypatch.setattr(WhatsApp, "templates", failed)
    for _ in range(5):
        due(campaign["job"])
        assert run_once()
    with SessionLocal() as db:
        job = db.get(Job, campaign["job"])
        assert job.state == "queued" and job.attempts == 0
        assert "Template check on hold" in job.error
        assert db.get(Recipient, campaign["recipient"]).state == "queued"
        assert db.scalar(select(func.count()).select_from(Message)) == 0
        assert setting_value(db, refresh.REFRESH_STATE)["retry_at"]
    assert len(calls) == 1


def test_refresh_recovers_after_backoff_without_duplicate_opening(campaign, monkeypatch):
    monkeypatch.setattr(WhatsApp, "templates", lambda self: (_ for _ in ()).throw(ProviderError("offline")))
    assert run_once()
    with SessionLocal() as db:
        store_setting(db, refresh.REFRESH_STATE, {"retry_at": ""})
        db.commit()
    monkeypatch.setattr(WhatsApp, "templates", lambda self: [record()])
    due(campaign["job"])
    assert run_once()
    with SessionLocal() as db:
        recipient = db.get(Recipient, campaign["recipient"])
        assert recipient.state == "prepared" and not recipient.reason
        prepare_opening(db, recipient.id)
        assert db.scalar(select(func.count()).select_from(Message)) == 1


@pytest.mark.parametrize("problem", ["paused", "missing", "body", "footer", "buttons", "header", "category"])
def test_approval_and_content_failures_remain_held(campaign, monkeypatch, problem):
    value = record()
    if problem == "paused":
        value["status"] = "PAUSED"
    elif problem == "body":
        value["components"][1]["text"] += " changed"
    elif problem == "footer":
        value["components"][2]["text"] += " changed"
    elif problem == "buttons":
        value["components"][3]["buttons"].reverse()
    elif problem == "header":
        value["components"][0]["format"] = "TEXT"
    elif problem == "category":
        value["category"] = "UTILITY"
    calls = []
    monkeypatch.setattr(WhatsApp, "templates", lambda self: calls.append(True) or ([] if problem == "missing" else [value]))
    assert run_once()
    due(campaign["job"])
    assert run_once()
    with SessionLocal() as db:
        assert db.get(Recipient, campaign["recipient"]).state == "queued"
        assert db.get(Job, campaign["job"]).state == "queued"
        assert db.scalar(select(func.count()).select_from(Message)) == 0
    assert len(calls) == 1


def test_send_time_refresh_failure_holds_prepared_message(campaign, monkeypatch):
    monkeypatch.setattr(WhatsApp, "templates", lambda self: [record()])
    assert run_once()
    with SessionLocal() as db:
        db.get(TemplateBinding, campaign["binding"]).checked_at = now() - timedelta(hours=2)
        message = db.scalar(select(Message))
        message_id = message.id
        send_job = db.scalar(select(Job).where(Job.kind == "send"))
        send_job_id = send_job.id
        db.commit()
    monkeypatch.setattr(WhatsApp, "templates", lambda self: (_ for _ in ()).throw(ProviderError("offline")))
    assert run_once()
    with SessionLocal() as db:
        assert db.get(Message, message_id).state == "held"
        assert db.get(Message, message_id).attempts == 0
        assert db.get(Recipient, campaign["recipient"]).state == "prepared"
        assert db.get(Conversation, db.get(Message, message_id).conversation_id).state == "awaiting_reply"
        assert db.get(Job, send_job_id).state == "queued"
        store_setting(db, refresh.REFRESH_STATE, {"retry_at": ""})
        db.commit()
    monkeypatch.setattr(WhatsApp, "templates", lambda self: [record()])
    sends = []
    monkeypatch.setattr(WhatsApp, "send", lambda self, wire: sends.append(wire) or "wamid.mock-only")
    due(send_job_id)
    assert run_once()
    with SessionLocal() as db:
        assert db.get(Message, message_id).state == "submitted"
        assert db.get(Message, message_id).attempts == 1
        assert not db.get(Recipient, campaign["recipient"]).reason
    assert len(sends) == 1


def test_frozen_campaign_content_must_match_even_after_refresh(campaign, monkeypatch):
    monkeypatch.setattr(WhatsApp, "templates", lambda self: [record()])
    with SessionLocal() as db:
        item = db.get(Campaign, campaign["campaign"])
        snapshot = copy.deepcopy(item.snapshot)
        snapshot["campaigns"]["personal_loan"]["languages"]["en"]["body"] += " outdated"
        item.snapshot = snapshot
        db.commit()
    assert run_once()
    with SessionLocal() as db:
        assert db.get(Recipient, campaign["recipient"]).state == "queued"
        assert "snapshot" in db.get(Job, campaign["job"]).error
        assert db.scalar(select(func.count()).select_from(Message)) == 0


def test_opt_out_is_still_excluded_without_refresh(campaign):
    with SessionLocal() as db:
        db.get(Customer, campaign["customer"]).suppressed = True
        db.commit()
    assert run_once()
    with SessionLocal() as db:
        assert db.get(Recipient, campaign["recipient"]).state == "skipped"
        assert db.get(Recipient, campaign["recipient"]).reason == "Opted out"


def test_fresh_binding_and_simulation_do_not_call_meta(campaign):
    with SessionLocal() as db:
        db.get(TemplateBinding, campaign["binding"]).checked_at = now()
        item = db.get(Campaign, campaign["campaign"])
        assert refresh.campaign_readiness(db, item, "en") == ""
        item.mode = "simulation"
        assert refresh.campaign_readiness(db, item, "en") == ""
