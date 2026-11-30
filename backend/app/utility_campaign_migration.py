"""Install reviewed utility mappings without rewriting campaign history."""

import argparse
import json
from pathlib import Path

from sqlalchemy import select

from .catalogue import CATALOGUE
from .db import SessionLocal, now
from .models import TemplateBinding
from .whatsapp import validate_template


def migrate_bindings(db, records, campaign_keys=None, *, allow_pending=False):
    indexed = {(r["name"], r["language"]): r for r in records}
    selected = (
        set(campaign_keys)
        if campaign_keys is not None
        else {key for key, c in CATALOGUE["campaigns"].items() if c.get("utility")}
    )
    if not selected or any(not CATALOGUE["campaigns"].get(key, {}).get("utility") for key in selected):
        raise ValueError("Select existing utility campaigns only")
    changes = []
    for key, campaign in CATALOGUE["campaigns"].items():
        if key not in selected:
            continue
        expected = campaign["languages"]["en"]
        record = indexed.get((expected["template_name"], expected["meta_language"]))
        allowed_statuses = {"APPROVED", "PENDING"} if allow_pending else {"APPROVED"}
        if not record or record["status"] not in allowed_statuses:
            raise ValueError("Utility template is not approved: " + key)
        error = validate_template(record, expected)
        if error:
            raise ValueError(key + ": " + error)
        binding = db.scalar(
            select(TemplateBinding).where(
                TemplateBinding.campaign_key == key, TemplateBinding.language == "en"
            )
        )
        allowed = {expected["template_name"]}
        if key == "utility_home_loan":
            allowed.add("utility_demo")
        if binding and binding.template_name not in allowed:
            raise ValueError("Existing mapping changed: " + key)
        changes.append((key, expected, binding, record["status"]))
    if len(changes) != len(selected):
        raise ValueError("Not all selected utility mappings were validated")
    for key, expected, binding, status in changes:
        if not binding:
            binding = TemplateBinding(campaign_key=key, language="en")
            db.add(binding)
        binding.template_name = expected["template_name"]
        binding.meta_language = expected["meta_language"]
        binding.media_id = ""
        binding.status, binding.checked_at, binding.match_error = status, now(), ""
    db.flush()
    return [key for key, _, _, _ in changes]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--contracts", required=True)
    parser.add_argument("--campaign", action="append")
    parser.add_argument("--allow-pending", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as db:
        keys = migrate_bindings(
            db, json.loads(Path(args.contracts).read_text()), args.campaign, allow_pending=args.allow_pending
        )
        db.commit()
    print(json.dumps({"updated_campaigns": keys, "history_rewritten": False}))
