import copy
import json

import pytest
from sqlalchemy import func, select

from backend.app.catalogue import CATALOGUE
from backend.app.config import ROOT
from backend.app.db import SessionLocal
from backend.app.models import TemplateBinding
from backend.app.utility_campaign_migration import migrate_bindings


def test_business_utility_reuses_business_flow():
    campaign = CATALOGUE["campaigns"]["utility_business_loan"]
    assert campaign["product"] == campaign["base_campaign"] == "business_loan"
    assert campaign["start"] == CATALOGUE["campaigns"]["business_loan"]["start"] == "business.purpose"
    assert campaign["languages"]["en"]["template_name"] == "utility_business_loan_v2"
    assert list(CATALOGUE["campaigns"]).index("utility_business_loan") < 7


def test_business_migration_only_creates_selected_mapping():
    records = json.loads((ROOT / "backend/business-utility-template-contract.json").read_text())
    with SessionLocal() as db:
        other = TemplateBinding(
            campaign_key="utility_home_loan",
            language="en",
            template_name="unchanged",
            meta_language="en",
            status="PAUSED",
            media_id="preserve",
        )
        db.add(other)
        db.flush()
        invalid = copy.deepcopy(records)
        invalid[0]["status"] = "PENDING"
        with pytest.raises(ValueError):
            migrate_bindings(db, invalid, ["utility_business_loan"])
        assert db.scalar(select(func.count()).select_from(TemplateBinding)) == 1
        for _ in range(2):
            assert migrate_bindings(db, records, ["utility_business_loan"]) == ["utility_business_loan"]
        assert db.scalar(select(func.count()).select_from(TemplateBinding)) == 2
        assert (other.template_name, other.status, other.media_id) == ("unchanged", "PAUSED", "preserve")
        binding = db.scalar(
            select(TemplateBinding).where(TemplateBinding.campaign_key == "utility_business_loan")
        )
        assert binding.status == "APPROVED" and binding.template_name == "utility_business_loan_v2"
        assert not binding.media_id and not binding.match_error
