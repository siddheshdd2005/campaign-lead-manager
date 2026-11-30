import copy

import pytest
from sqlalchemy import func, select

from backend.app.campaigns import audience, readiness
from backend.app.catalogue import CATALOGUE
from backend.app.db import SessionLocal
from backend.app.flows import inbound, node_content
from backend.app.home_campaign_migration import migrate_bindings
from backend.app.models import Conversation, Customer, ImportBatch, ImportRow, Lead, Message, TemplateBinding
from backend.app.worker import prepare_opening
from backend.tests.test_application import choose, lab
from backend.tests.test_home_loan_utility import BODY, make_campaign, utility_record


def test_regular_home_marketing_opening_is_restored_exactly():
    home = CATALOGUE["campaigns"]["home_loan"]["languages"]["en"]
    assert home["template_name"] == "monyfriend_home_loan_intro_v1"
    assert home["body"] == "Thinking about your own home, or transferring an existing home loan? Money Friend can help you explore your options. Shall we talk?"
    assert home["footer"] == "Reply STOP to stop promotional messages."
    assert home.get("category", "MARKETING") == "MARKETING"
    assert home.get("header_format", "IMAGE") == "IMAGE"
    assert home["options"] == [
        {"label": "Interested", "next": "home.purpose"},
        {"label": "Stop", "next": "stop"},
        {"label": "More details", "next": "loan.details"},
    ]
    utility = CATALOGUE["campaigns"]["utility_home_loan"]
    assert utility["title"] == "Utility Home Loan" and utility["product"] == "home_loan"
    assert list(utility["languages"]) == ["en"]
    assert utility["start"] == CATALOGUE["campaigns"]["home_loan"]["start"] == "home.purpose"


def test_utility_creates_home_loan_leads_in_worker_and_lab(client):
    response = client.post("/api/test-lab", json={"campaign_key": "utility_home_loan", "language": "en"})
    assert response.status_code == 200
    with SessionLocal() as db:
        conversation = db.get(Conversation, response.json()["conversation_id"])
        assert conversation.product == "home_loan"
        choose(db, conversation)
        assert conversation.node == "home.purpose"
        assert db.scalar(select(Lead).where(Lead.conversation_id == conversation.id)).product == "home_loan"


def test_worker_keeps_campaign_identity_separate_from_product():
    with SessionLocal() as db:
        campaign, recipient, _ = make_campaign(db)
        campaign.mode = "simulation"
        prepare_opening(db, recipient.id)
        conversation = db.scalar(select(Conversation))
        assert conversation.product == "home_loan"
        assert conversation.flow_snapshot["source_campaign"] == "utility_home_loan"
        assert conversation.campaign_id == campaign.id


def test_unsupported_utility_opening_language_is_rejected_before_creating_records(client):
    response = client.post("/api/test-lab", json={"campaign_key": "utility_home_loan", "language": "hi"})
    assert response.status_code == 400 and "language" in response.json()["detail"]
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Customer)) == 0
        assert readiness(db, "utility_home_loan", "hi", "simulation") == "Campaign opening is not available in Hindi"


def test_mixed_audience_excludes_hindi_only_for_utility_opening():
    with SessionLocal() as db:
        batch = ImportBatch(filename="mixed.xlsx", path="", user_id="test-admin", status="ready")
        db.add(batch)
        db.flush()
        for i, lang in enumerate(["en", "hi", ""]):
            customer = Customer(phone="+1202555010" + str(i), name="Customer " + str(i))
            db.add(customer)
            db.flush()
            db.add(ImportRow(batch_id=batch.id, row_number=i + 2, name=customer.name, phone=customer.phone, customer_id=customer.id, language=lang))
        db.flush()
        utility = audience(db, batch.id, "utility_home_loan", mode="simulation")
        assert utility["eligible"] == 2 and utility["excluded_count"] == 1
        assert utility["excluded"][0]["row_number"] == 3
        assert utility["excluded"][0]["reason"] == "Campaign opening is not available in Hindi"
        assert audience(db, batch.id, "home_loan", mode="simulation")["eligible"] == 3


def test_hindi_request_after_english_opening_keeps_followup_flow_working():
    with SessionLocal() as db:
        conversation = lab(db, "utility_home_loan")
        inbound(db, {"id": "hindi-request", "type": "text", "text": {"body": "Hindi"}, "from": db.get(Customer, conversation.customer_id).phone.lstrip("+")}, mode="simulation", conversation_id=conversation.id)
        db.flush()
        assert conversation.language == "hi" and conversation.node == "opening"
        assert node_content(conversation)["body"] == BODY
        choose(db, conversation)
        assert conversation.node == "home.purpose"
        assert node_content(conversation) == CATALOGUE["nodes"]["home.purpose"]["languages"]["hi"]


def test_historical_utility_conversation_keeps_its_frozen_opening():
    with SessionLocal() as db:
        conversation = lab(db, "home_loan")
        frozen = copy.deepcopy(conversation.flow_snapshot)
        frozen["campaigns"]["home_loan"]["languages"]["en"] = copy.deepcopy(CATALOGUE["campaigns"]["utility_home_loan"]["languages"]["en"])
        conversation.flow_snapshot = frozen
        db.flush()
        assert node_content(conversation)["body"] == BODY
        choose(db, conversation)
        assert conversation.node == "home.purpose"
        assert node_content(conversation) == CATALOGUE["nodes"]["home.purpose"]["languages"]["en"]


def test_restored_marketing_worker_wire_keeps_image_and_three_buttons():
    with SessionLocal() as db:
        campaign, recipient, binding = make_campaign(db, key="home_loan")
        campaign.mode = "simulation"
        prepare_opening(db, recipient.id)
        message = db.scalar(select(Message))
        assert message.payload["wire"]["template"]["name"] == "monyfriend_home_loan_intro_v1"
        assert [c["type"] for c in message.payload["wire"]["template"]["components"]] == ["header", "button", "button", "button"]
        assert message.payload["image"] == "/media/home_loan/en"


def marketing_record():
    content = CATALOGUE["campaigns"]["home_loan"]["languages"]["en"]
    return {"name": content["template_name"], "language": "en", "status": "APPROVED", "category": "MARKETING", "components": [
        {"type": "HEADER", "format": "IMAGE"},
        {"type": "BODY", "text": content["body"]},
        {"type": "FOOTER", "text": content["footer"]},
        {"type": "BUTTONS", "buttons": [{"type": "QUICK_REPLY", "text": o["label"]} for o in content["options"]]},
    ]}


def test_mapping_migration_is_idempotent_and_only_changes_two_bindings():
    with SessionLocal() as db:
        home = TemplateBinding(campaign_key="home_loan", language="en", template_name="utility_demo", meta_language="en", status="APPROVED")
        hindi = TemplateBinding(campaign_key="home_loan", language="hi", template_name="custom-hindi", meta_language="hi", media_id="keep-this-image")
        db.add_all([home, hindi])
        db.commit()
        original_id = home.id
        first = migrate_bindings(db, [marketing_record(), utility_record()], "verified-image")
        db.commit()
        second = migrate_bindings(db, [marketing_record(), utility_record()], "verified-image")
        db.commit()
        assert first == second and first["home_loan"] == original_id
        assert db.scalar(select(func.count()).select_from(TemplateBinding)) == 3
        assert home.template_name == "monyfriend_home_loan_intro_v1" and home.media_id == "verified-image"
        assert hindi.template_name == "custom-hindi" and hindi.media_id == "keep-this-image"
        utility = db.get(TemplateBinding, first["utility_home_loan"])
        assert utility.template_name == "utility_home_loan" and utility.media_id == ""


@pytest.mark.parametrize("problem", ["missing", "rejected", "changed-body", "no-image", "custom-mapping"])
def test_mapping_migration_fails_before_altering_existing_mapping(problem):
    with SessionLocal() as db:
        home = TemplateBinding(campaign_key="home_loan", language="en", template_name="utility_demo", meta_language="en", status="APPROVED")
        db.add(home)
        db.commit()
        records = [marketing_record(), utility_record()]
        media_id = "verified-image"
        if problem == "missing":
            records.pop()
        elif problem == "rejected":
            records[1]["status"] = "REJECTED"
        elif problem == "changed-body":
            records[1]["components"][0]["text"] += "changed"
        elif problem == "no-image":
            media_id = ""
        elif problem == "custom-mapping":
            home.template_name = "user-custom-template"
        before = home.template_name
        with pytest.raises(ValueError):
            migrate_bindings(db, records, media_id)
        assert home.template_name == before
        assert db.scalar(select(func.count()).select_from(TemplateBinding)) == 1
