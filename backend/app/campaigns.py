from datetime import timedelta

from sqlalchemy import func, select

from .catalogue import CATALOGUE
from .config import settings
from .contact_eligibility import effective_campaign_at, retryable_failed_opening
from .db import now
from .models import (
    Conversation,
    Customer,
    ImportRow,
    Recipient,
    TemplateBinding,
)
from .security import secret_value, setting_value


def exclusion(db, customer, *, ignore_conversation=None, frequency=True, mode="live"):
    if customer.suppressed:
        return "Opted out"
    active = select(Conversation.id).where(
        Conversation.customer_id == customer.id,
        Conversation.mode == mode,
        Conversation.state.in_(["awaiting_reply", "human"]),
        ~retryable_failed_opening(),
    )
    if ignore_conversation:
        active = active.where(Conversation.id != ignore_conversation)
    if db.scalar(active.limit(1)):
        return "Active conversation or human handover"
    if frequency and customer.last_campaign_at:
        cutoff = now() - timedelta(days=settings.campaign_frequency_days)
        if customer.last_campaign_at > cutoff:
            last_contact = (
                effective_campaign_at(db, customer) if mode == "live" else customer.last_campaign_at
            )
            if last_contact and last_contact > cutoff:
                days = settings.campaign_frequency_days
                return f"Campaign sent within {days} {'day' if days == 1 else 'days'}"
    return ""


def readiness(db, campaign_key, lang, mode):
    if lang not in CATALOGUE["campaigns"][campaign_key]["languages"]:
        return "Campaign opening is not available in " + ("Hindi" if lang == "hi" else "English")
    if mode == "simulation":
        return ""
    if not setting_value(db, "sending_enabled", settings.whatsapp_send_enabled):
        return "Live sending is disabled in server configuration"
    if not secret_value(db, "whatsapp_app_secret", settings.whatsapp_app_secret) or not secret_value(
        db, "whatsapp_access_token", settings.whatsapp_access_token
    ):
        return "Configure the Meta app secret and access token before live sending"
    if setting_value(db, "global_pause", False):
        return "Global sending pause is on"
    base_campaign = CATALOGUE["campaigns"][campaign_key].get("base_campaign", campaign_key)
    if base_campaign in ["general_insurance", "insurance", "loans_insurance"] and not setting_value(
        db, "general_subtypes_confirmed", settings.general_insurance_subtypes_confirmed
    ):
        return "Confirm the proposed insurance subtypes before live sending"
    binding = db.scalar(
        select(TemplateBinding).where(
            TemplateBinding.campaign_key == campaign_key, TemplateBinding.language == lang
        )
    )
    if not binding or binding.status != "APPROVED" or binding.match_error:
        return "Template not synced, approved and matched to this workflow"
    if not binding.checked_at or binding.checked_at < now() - timedelta(hours=1):
        return "Refresh Meta template status before sending"
    opening = CATALOGUE["campaigns"][campaign_key]["languages"][lang]
    if opening.get("header_format", "IMAGE") != "NONE" and not binding.media_id:
        return "Upload campaign media to Meta first"
    return ""


def test_recipient_allowed(db, customer):
    return customer.phone in setting_value(db, "test_recipient_phones", [])


def audience(db, batch_id, campaign_key, default_language="en", mode="live", test_campaign=False):
    rows = db.scalars(
        select(ImportRow).where(ImportRow.batch_id == batch_id).order_by(ImportRow.row_number)
    ).all()
    included, excluded = [], []
    languages = {"en": 0, "hi": 0}
    for row in rows:
        reason = row.reason
        customer = db.get(Customer, row.customer_id) if row.customer_id else None
        lang = row.language or default_language
        if not reason and lang not in CATALOGUE["campaigns"][campaign_key]["languages"]:
            reason = "Campaign opening is not available in " + ("Hindi" if lang == "hi" else "English")
        if not reason and customer:
            if test_campaign and not test_recipient_allowed(db, customer):
                reason = "Not an approved internal test recipient"
            reason = (
                reason
                or exclusion(db, customer, mode=mode, frequency=not test_campaign)
                or readiness(db, campaign_key, lang, mode)
            )
        if reason or not customer:
            excluded.append(
                {
                    "row_number": row.row_number,
                    "name": row.name,
                    "phone": row.phone,
                    "reason": reason or "Invalid row",
                }
            )
        else:
            included.append(
                {
                    "customer_id": customer.id,
                    "phone": customer.phone,
                    "name": row.name or customer.name,
                    "language": lang,
                }
            )
            languages[lang] += 1
    return {
        "total": len(rows),
        "eligible": len(included),
        "excluded_count": len(excluded),
        "languages": languages,
        "included": included,
        "excluded": excluded,
    }


def metrics(db, campaign_id):
    return dict(
        db.execute(
            select(Recipient.state, func.count())
            .where(Recipient.campaign_id == campaign_id)
            .group_by(Recipient.state)
        ).all()
    )
