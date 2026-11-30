import json

from .config import ROOT, settings
from .models import TemplateBinding, User
from .security import password_hash

CATALOGUE = json.loads((ROOT / "flows/runtime_flow_v1.json").read_text())


def seed(db):
    from sqlalchemy import select

    if not db.scalar(select(User).limit(1)):
        if not settings.admin_password or not settings.encryption_key or not settings.webhook_verify_token:
            raise RuntimeError("Generate local .env secrets before starting the API.")
        db.add(
            User(
                email=settings.admin_email.lower(),
                name="Administrator",
                role="admin",
                password_hash=password_hash(settings.admin_password),
            )
        )
    for key, campaign in CATALOGUE["campaigns"].items():
        for lang, opening in campaign["languages"].items():
            existing = db.scalar(
                select(TemplateBinding).where(
                    TemplateBinding.campaign_key == key, TemplateBinding.language == lang
                )
            )
            if not existing:
                db.add(
                    TemplateBinding(
                        campaign_key=key,
                        language=lang,
                        template_name=opening["template_name"],
                        meta_language=opening["meta_language"],
                    )
                )
    db.commit()
