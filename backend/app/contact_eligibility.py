"""Campaign eligibility based on delivery evidence, without discarding history."""

from datetime import datetime, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import aliased

from .models import Conversation, DeliveryEvent, Lead, Message, Recipient


def retryable_failed_opening():
    """SQL predicate: a failed opening with no evidence of a real conversation.

    Keep the record intact so a delayed customer reply still routes normally.
    In-flight/ambiguous sends, handovers, replies and delivery proof never qualify.
    """
    failed_recipient = (
        select(Recipient.id)
        .where(
            Recipient.id == Conversation.recipient_id,
            Recipient.state == "failed",
            Recipient.responded.is_(False),
        )
        .correlate(Conversation)
        .exists()
    )
    failed_message = (
        select(Message.id)
        .where(
            Message.conversation_id == Conversation.id,
            Message.direction == "outbound",
            Message.kind == "template",
            Message.state == "failed",
        )
        .correlate(Conversation)
        .exists()
    )
    activity = (
        select(Message.id)
        .where(
            Message.conversation_id == Conversation.id,
            or_(
                Message.direction == "inbound",
                and_(Message.direction == "outbound", Message.state.not_in(["failed", "cancelled"])),
            ),
        )
        .correlate(Conversation)
        .exists()
    )
    lead = select(Lead.id).where(Lead.conversation_id == Conversation.id).correlate(Conversation).exists()
    delivery = (
        select(DeliveryEvent.id)
        .join(Message, Message.provider_id == DeliveryEvent.provider_id)
        .where(
            Message.conversation_id == Conversation.id,
            DeliveryEvent.status.in_(["delivered", "read"]),
        )
        .correlate(Conversation)
        .exists()
    )
    return and_(
        Conversation.mode == "live",
        Conversation.state == "awaiting_reply",
        Conversation.node == "opening",
        Conversation.assigned_to.is_(None),
        failed_recipient,
        failed_message,
        ~activity,
        ~lead,
        ~delivery,
    )


def effective_campaign_at(db, customer):
    """Ignore cooldown timestamps left by definitively failed submissions.

    The stored field is kept for history/legacy records. Only customers with a
    recorded live template failure need reconciliation against message evidence.
    """
    common = (
        Message.customer_id == customer.id,
        Message.direction == "outbound",
        Message.kind == "template",
        Conversation.mode == "live",
    )
    failed = db.scalar(
        select(Message.id)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(
            *common,
            Message.state == "failed",
        )
        .limit(1)
    )
    if not failed:
        return customer.last_campaign_at
    inbound = aliased(Message)
    replied = (
        select(inbound.id)
        .where(
            inbound.conversation_id == Message.conversation_id,
            inbound.direction == "inbound",
        )
        .correlate(Message)
        .exists()
    )
    delivered = (
        select(DeliveryEvent.id)
        .where(
            DeliveryEvent.provider_id == Message.provider_id,
            DeliveryEvent.status.in_(["delivered", "read"]),
        )
        .correlate(Message)
        .exists()
    )
    rows = db.execute(
        select(
            Message.provider_id,
            Message.payload,
            Message.created_at,
            Message.updated_at,
        )
        .join(Conversation, Message.conversation_id == Conversation.id)
        .outerjoin(
            Recipient,
            Recipient.id == Message.recipient_id,
        )
        .where(
            *common,
            or_(
                Message.state.in_(["sending", "uncertain", "submitted", "sent", "delivered", "read"]),
                and_(Message.state == "failed", or_(Recipient.responded.is_(True), replied, delivered)),
            ),
        )
    ).all()
    stamps = []
    for provider_id, payload, created_at, updated_at in rows:
        stamp = None
        try:
            value = payload.get("submitted_at")
            if value:
                stamp = datetime.fromisoformat(value)
                if stamp.tzinfo:
                    stamp = stamp.astimezone(timezone.utc).replace(tzinfo=None)
        except (ValueError, TypeError):
            pass
        if stamp is None and provider_id:
            stamp = db.scalar(
                select(DeliveryEvent.timestamp)
                .where(
                    DeliveryEvent.provider_id == provider_id,
                    DeliveryEvent.status.in_(["sent", "delivered", "read"]),
                )
                .order_by(DeliveryEvent.timestamp)
                .limit(1)
            )
        stamps.append(stamp or updated_at or created_at)
    return max(stamps) if stamps else None
