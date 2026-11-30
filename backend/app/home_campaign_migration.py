"""One-time, transactional remapping of the two Home Loan campaign openings."""

import argparse
import json
from pathlib import Path

from sqlalchemy import select

from backend.app.catalogue import CATALOGUE
from backend.app.db import SessionLocal, now
from backend.app.models import TemplateBinding
from backend.app.whatsapp import validate_template


def migrate_bindings(db, records, marketing_media_id):
    if not marketing_media_id:
        raise ValueError("Restoring the marketing opening requires its verified image ID.")
    indexed = {(r["name"], r["language"]): r for r in records}
    changes = []
    for key in ("home_loan", "utility_home_loan"):
        expected = CATALOGUE["campaigns"][key]["languages"]["en"]
        record = indexed.get((expected["template_name"], expected["meta_language"]))
        if not record or record["status"] != "APPROVED":
            raise ValueError("The required opening is not approved: " + key)
        error = validate_template(record, expected)
        if error:
            raise ValueError(key + ": " + error)
        binding = db.scalar(select(TemplateBinding).where(
            TemplateBinding.campaign_key == key, TemplateBinding.language == "en"
        ))
        if key == "home_loan" and not binding:
            raise ValueError("The existing Home Loan English mapping is missing.")
        allowed_names = {expected["template_name"]}
        if key == "home_loan":
            allowed_names.add("utility_demo")
        if binding and binding.template_name not in allowed_names:
            raise ValueError("The campaign mapping has changed; review before replacing it: " + key)
        changes.append((key, expected, binding))

    # Validate both targets before altering either. The caller owns the commit.
    result = {}
    for key, expected, binding in changes:
        if not binding:
            binding = TemplateBinding(campaign_key=key, language="en")
            db.add(binding)
        binding.template_name = expected["template_name"]
        binding.meta_language = expected["meta_language"]
        binding.media_id = marketing_media_id if key == "home_loan" else ""
        binding.status, binding.checked_at, binding.match_error = "APPROVED", now(), ""
        db.flush()
        result[key] = binding.id
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--contracts", required=True)
    parser.add_argument("--media-id", required=True)
    args = parser.parse_args()
    records = json.loads(Path(args.contracts).read_text())
    with SessionLocal() as db:
        ids = migrate_bindings(db, records, args.media_id)
        db.commit()
    print(json.dumps({"updated_campaigns": list(ids), "history_rewritten": False}))
