import copy
import json

import pytest
from sqlalchemy import func, select

from backend.app.catalogue import CATALOGUE
from backend.app.config import ROOT, settings
from backend.app.db import SessionLocal
from backend.app.models import Conversation, Message, TemplateBinding
from backend.app.utility_campaign_migration import migrate_bindings
from backend.app.whatsapp import validate_template
from backend.app.worker import prepare_opening
from backend.tests.test_application import choose, lab
from backend.tests.test_home_loan_utility import make_campaign

KEYS = [key for key, c in CATALOGUE["campaigns"].items() if c.get("utility")]
RECORDS = json.loads((ROOT / "backend/utility-template-contracts.json").read_text())


def test_utilities_are_first_and_share_existing_starts():
    assert list(CATALOGUE["campaigns"])[:8] == KEYS
    assert KEYS[0] == "utility_home_loan" and len(KEYS) == 8
    for key in KEYS:
        campaign = CATALOGUE["campaigns"][key]
        original = CATALOGUE["campaigns"][campaign["base_campaign"]]
        assert campaign["start"] == original["start"]
        assert list(campaign["languages"]) == ["en"]
        opening = campaign["languages"]["en"]
        assert opening["category"] == "UTILITY" and opening["header_format"] == "NONE"
        assert "media_path" not in opening
        assert opening["options"] == (
            original["languages"]["en"]["options"]
            if campaign["base_campaign"] == "agent_partnership"
            else [
                {"label": "Check Now", "next": original["start"]},
                {"label": "Stop", "next": "stop"},
            ]
        )
        record = next(r for r in RECORDS if r["name"] == opening["template_name"])
        assert validate_template(record, opening) == ""


@pytest.mark.parametrize("key", KEYS)
def test_utility_buttons_enter_existing_flow_or_stop(key):
    with SessionLocal() as db:
        conversation = lab(db, key)
        choose(db, conversation, 0)
        assert conversation.node == CATALOGUE["campaigns"][key]["start"]
        stopped = lab(db, key)
        if CATALOGUE["campaigns"][key]["base_campaign"] == "agent_partnership":
            from backend.tests.test_agent_partnership import reply

            reply(db, stopped, text="STOP")
        else:
            choose(db, stopped, 1)
        assert stopped.state == "stopped"


@pytest.mark.parametrize("key", KEYS)
def test_utility_wire_has_exact_template_and_no_header(key, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_send_enabled", True)
    monkeypatch.setattr(settings, "general_insurance_subtypes_confirmed", True)
    with SessionLocal() as db:
        campaign, recipient, binding = make_campaign(db, key=key)
        prepare_opening(db, recipient.id)
        message = db.scalar(select(Message))
        assert message.payload["wire"]["template"]["name"] == binding.template_name
        components = message.payload["wire"]["template"]["components"]
        assert [c["type"] for c in components] == ["button"] * len(
            CATALOGUE["campaigns"][key]["languages"]["en"]["options"]
        )
        assert message.payload["image"] == ""
        assert db.scalar(select(Conversation)).product == CATALOGUE["campaigns"][key]["product"]


def test_migration_is_atomic_validated_and_idempotent():
    with SessionLocal() as db:
        old = TemplateBinding(
            campaign_key="utility_home_loan",
            language="en",
            template_name="utility_demo",
            meta_language="en",
            media_id="old-unused",
        )
        unrelated = TemplateBinding(
            campaign_key="personal_loan",
            language="en",
            template_name="keep",
            meta_language="en",
            media_id="keep-image",
        )
        db.add_all([old, unrelated])
        db.flush()
        old_id = old.id
        bad = copy.deepcopy(RECORDS)
        bad[-1]["status"] = "PENDING"
        with pytest.raises(ValueError):
            migrate_bindings(db, bad)
        assert (
            old.template_name == "utility_demo"
            and db.scalar(select(func.count()).select_from(TemplateBinding)) == 2
        )
        approved = copy.deepcopy(RECORDS)
        for record in approved:
            record["status"] = "APPROVED"
        migrate_bindings(db, approved)
        db.flush()
        migrate_bindings(db, approved)
        db.flush()
        assert old.id == old_id and old.template_name == "utility_home_loan"
        assert db.scalar(select(func.count()).select_from(TemplateBinding)) == 9
        assert unrelated.template_name == "keep" and unrelated.media_id == "keep-image"
        for binding in db.scalars(select(TemplateBinding).where(TemplateBinding.campaign_key.in_(KEYS))):
            assert binding.status == "APPROVED" and not binding.match_error and not binding.media_id


@pytest.mark.parametrize("key", KEYS)
def test_utility_image_endpoint_is_unavailable(client, key):
    assert client.get("/media/" + key + "/en").status_code == 404
