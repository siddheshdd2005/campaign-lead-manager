"""Refresh campaign template approval without losing queued recipients."""

import logging
import math
from datetime import datetime, timedelta

from sqlalchemy import select

from .campaigns import readiness
from .catalogue import CATALOGUE
from .db import now
from .models import TemplateBinding
from .security import setting_value, store_setting
from .whatsapp import WhatsApp, validate_template

logger = logging.getLogger("monyfriend.worker")
REFRESH_STATE = "campaign_template_refresh_v1"
STALE_REASON = "Refresh Meta template status before sending"
MATCH_REASON = "Template not synced, approved and matched to this workflow"


class TemplateRefreshPending(Exception):
    def __init__(self, reason, seconds=60):
        super().__init__("Template check on hold: " + reason)
        self.seconds = max(1, seconds)


def _snapshot_error(campaign, language, binding):
    """Fresh approval must cover the immutable content this campaign will send."""
    try:
        frozen = campaign.snapshot["bindings"][language]
        expected = campaign.snapshot["campaigns"][campaign.campaign_key]["languages"][language]
        current = CATALOGUE["campaigns"][campaign.campaign_key]["languages"][language]
        if (frozen["template_name"], frozen["meta_language"]) != (
            binding.template_name, binding.meta_language
        ):
            return "Campaign template mapping changed; review the campaign snapshot."
        if expected.get("header_format", "IMAGE") != "NONE" and not frozen.get("media_id"):
            return "Campaign snapshot has no uploaded image."
        if any(expected.get(k, default) != current.get(k, default) for k, default in (
            ("category", "MARKETING"), ("header_format", "IMAGE")
        )):
            return "Campaign template category/header changed; review the campaign snapshot."
        if any(expected[k].strip() != current[k].strip() for k in ("body", "footer")) or (
            [o["label"] for o in expected["options"]]
            != [o["label"] for o in current["options"]]
        ):
            return "Campaign content differs from the checked catalogue; review the campaign snapshot."
    except (KeyError, TypeError, AttributeError):
        return "Campaign snapshot is incomplete; review the campaign before sending."
    return ""


def campaign_readiness(db, campaign, language):
    if campaign.mode == "simulation":
        return ""
    reason = readiness(db, campaign.campaign_key, language, campaign.mode)
    if reason not in ("", STALE_REASON, MATCH_REASON):
        raise TemplateRefreshPending(reason, 300)
    binding = db.scalar(select(TemplateBinding).where(
        TemplateBinding.campaign_key == campaign.campaign_key,
        TemplateBinding.language == language,
    ))
    checked = now()
    # Refresh with a ten-minute margin before the existing one-hour limit.
    needs_refresh = not binding or not binding.checked_at or (
        binding.checked_at <= checked - timedelta(minutes=50)
    ) or bool(reason)
    if needs_refresh:
        state = setting_value(db, REFRESH_STATE, {})
        retry_at = state.get("retry_at")
        if retry_at:
            remaining = (datetime.fromisoformat(retry_at) - checked).total_seconds()
            if remaining > 0:
                raise TemplateRefreshPending("Meta status refresh will retry shortly.", math.ceil(remaining))
        # A confirmed rejection/mismatch needs correction, not one API call per recipient.
        if reason == MATCH_REASON and binding and binding.checked_at:
            remaining = (binding.checked_at + timedelta(minutes=5) - checked).total_seconds()
            if remaining > 0:
                raise TemplateRefreshPending(reason, math.ceil(remaining))
        try:
            records = WhatsApp(db).templates()  # read-only Meta request; never sends a message
            indexed = {(r["name"], r["language"]): r for r in records}
            updates = []
            for item in db.scalars(select(TemplateBinding)):
                record = indexed.get((item.template_name, item.meta_language))
                expected = CATALOGUE["campaigns"][item.campaign_key]["languages"][item.language]
                updates.append((
                    item, record["status"] if record else "NOT_FOUND",
                    validate_template(record, expected) if record else "Template name/language not found in WABA."
                ))
        except Exception:
            # Persist the shared cooldown before the worker rolls back its waiting job.
            # Keep logs free of tokens, recipient details and provider response bodies.
            store_setting(db, REFRESH_STATE, {
                "retry_at": (now() + timedelta(seconds=60)).isoformat(),
                "error": "Meta template refresh failed; retry scheduled.",
            })
            db.commit()
            logger.warning("Meta template refresh failed; campaign jobs will wait and retry.")
            raise TemplateRefreshPending("Meta refresh failed; retry scheduled.", 60) from None
        checked = now()
        for item, status, mismatch in updates:
            item.status, item.checked_at, item.match_error = status, checked, mismatch
        store_setting(db, REFRESH_STATE, {"retry_at": "", "error": "", "checked_at": checked.isoformat()})
        db.commit()
        logger.info("Campaign template status refreshed; checked %s bindings.", len(updates))
        reason = readiness(db, campaign.campaign_key, language, campaign.mode)
        if reason:
            raise TemplateRefreshPending(reason, 300)
        binding = db.scalar(select(TemplateBinding).where(
            TemplateBinding.campaign_key == campaign.campaign_key,
            TemplateBinding.language == language,
        ))
    snapshot_error = _snapshot_error(campaign, language, binding)
    if snapshot_error:
        raise TemplateRefreshPending(snapshot_error, 300)
    return ""
