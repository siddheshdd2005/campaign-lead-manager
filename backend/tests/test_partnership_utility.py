import copy
import json

import pytest
from sqlalchemy import select

from backend.app.catalogue import CATALOGUE
from backend.app.campaigns import readiness
from backend.app.config import ROOT, settings
from backend.app.db import SessionLocal
from backend.app.models import Conversation, Lead, Message, TemplateBinding
from backend.app.utility_campaign_migration import migrate_bindings
from backend.app.whatsapp import validate_template
from backend.app.worker import prepare_opening
from backend.tests.test_agent_partnership import reply
from backend.tests.test_application import lab
from backend.tests.test_home_loan_utility import make_campaign

KEY = "utility_agent_partnership"
RECORDS = json.loads((ROOT / "backend/partnership-utility-template-contract.json").read_text())


def test_exact_opening_and_original_button_destinations():
    campaign = CATALOGUE["campaigns"][KEY]
    original = CATALOGUE["campaigns"]["agent_partnership"]
    assert campaign["product"] == campaign["base_campaign"] == "agent_partnership"
    assert campaign["capture"] == original["capture"] == "agent_request"
    assert campaign["opt_out_node"] == original["opt_out_node"] == "agent.stop"
    assert campaign["languages"]["en"]["options"] == original["languages"]["en"]["options"]
    assert validate_template(RECORDS[0], campaign["languages"]["en"]) == ""
    assert list(CATALOGUE["campaigns"]).index(KEY) < 8


@pytest.mark.parametrize(
    "path,target,preference",
    [
        ([0, 0], "agent.partnership.callback.ack", "telephone"),
        ([0, 1], "agent.partnership.chat.ack", "chat"),
        ([1, 0], "agent.client.ack", "chat"),
        ([1, 1], "agent.client.ack", "chat"),
        ([2], "agent.callback.ack", "telephone"),
    ],
)
def test_all_utility_partnership_branches_preserve_handover(path, target, preference):
    with SessionLocal() as db:
        conversation = lab(db, KEY)
        for index in path:
            reply(db, conversation, index=index)
        assert conversation.node == target and conversation.state == "human"
        lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
        assert lead.product == "agent_partnership" and lead.contact_preference == preference
        assert lead.answers["agent_request"]
        reply(db, conversation, text="STOP")
        assert conversation.node == "agent.stop" and conversation.state == "stopped"


def test_pending_mapping_stays_blocked_and_can_be_approved_later(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_send_enabled", True)
    with SessionLocal() as db:
        records = copy.deepcopy(RECORDS)
        records[0]["status"] = "PENDING"
        with pytest.raises(ValueError):
            migrate_bindings(db, records, [KEY])
        migrate_bindings(db, records, [KEY], allow_pending=True)
        binding = db.scalar(select(TemplateBinding).where(TemplateBinding.campaign_key == KEY))
        assert binding.status == "PENDING"
        assert (
            readiness(db, KEY, "en", "live") == "Template not synced, approved and matched to this workflow"
        )
        records[0]["status"] = "APPROVED"
        migrate_bindings(db, records, [KEY])
        assert readiness(db, KEY, "en", "live") == ""


def test_prepared_message_is_headerless_three_button_template(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_send_enabled", True)
    with SessionLocal() as db:
        campaign, recipient, _ = make_campaign(db, key=KEY)
        prepare_opening(db, recipient.id)
        message = db.scalar(select(Message))
        assert message.payload["wire"]["template"]["name"] == "utility_real_estate_partnership"
        assert [c["type"] for c in message.payload["wire"]["template"]["components"]] == ["button"] * 3
        assert not message.payload["image"]
        assert message.payload["footer"] == CATALOGUE["campaigns"][KEY]["languages"]["en"]["footer"]
