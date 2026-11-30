from datetime import timedelta

import pytest

from backend.app import campaigns
from backend.app.config import settings
from backend.app.db import SessionLocal, now
from backend.app.models import Customer


@pytest.mark.parametrize(
    "days,elapsed,expected",
    [
        (1, timedelta(hours=24) - timedelta(seconds=1), "Campaign sent within 1 day"),
        (1, timedelta(hours=24), ""),
        (1, timedelta(hours=24, seconds=1), ""),
        (1, timedelta(days=2), ""),
        (7, timedelta(days=6), "Campaign sent within 7 days"),
        (7, timedelta(days=7), ""),
    ],
)
def test_cooldown_expires_at_configured_boundary(monkeypatch, days, elapsed, expected):
    checked_at = now()
    monkeypatch.setattr(campaigns, "now", lambda: checked_at)
    monkeypatch.setattr(settings, "campaign_frequency_days", days)
    with SessionLocal() as db:
        customer = Customer(phone="+919876543210", last_campaign_at=checked_at - elapsed)
        db.add(customer)
        db.flush()
        assert campaigns.exclusion(db, customer) == expected
        assert campaigns.exclusion(db, customer, frequency=False) == ""
