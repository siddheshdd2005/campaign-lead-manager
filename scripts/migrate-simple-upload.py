"""One-time local SQLite migration from seven upload columns to three.

Stop API/worker before running. Original database and workbook are backed up.
"""
import json
import shutil
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUT = ROOT / "outputs" / "01a0f6fb-ccf8-7292-b74b-3d1e06389ac9"
BATCH = "9b9bd457-64e0-49a9-87a1-dda9e329dc7e"

with sqlite3.connect(DATA / "monyfriend.db") as db:
    backup_path = DATA / "before-simple-upload.db"
    if not backup_path.exists():
        with sqlite3.connect(backup_path) as backup:
            db.backup(backup)
    source = db.execute("SELECT path FROM imports WHERE id=?", (BATCH,)).fetchone()
    if source:
        path = Path(source[0])
        backup = DATA / "before-simple-upload.xlsx"
        if not backup.exists():
            shutil.copy2(path, backup)
        shutil.copy2(OUTPUT / "monyfriend-current-contacts.xlsx", path)
        db.execute("UPDATE imports SET worksheets=? WHERE id=?", (json.dumps({"Recipients": ["name", "phone", "language"]}), BATCH))
    db.execute("DROP TABLE IF EXISTS consents")
    columns = {r[1] for r in db.execute("PRAGMA table_info(import_rows)")}
    if "metadata_json" in columns:
        db.execute("ALTER TABLE import_rows DROP COLUMN metadata_json")
    for id, mapping, summary in db.execute("SELECT id,mapping,summary FROM imports").fetchall():
        mapping, summary = json.loads(mapping), json.loads(summary)
        mapping = {"worksheet": mapping.get("worksheet", "Recipients"), "columns": {k:v for k,v in mapping.get("columns", {}).items() if k in {"name", "phone", "language"}}}
        summary.pop("consent_records_added", None)
        db.execute("UPDATE imports SET mapping=?,summary=? WHERE id=?", (json.dumps(mapping), json.dumps(summary), id))
    db.commit()
shutil.copy2(OUTPUT / "monyfriend-recipients.xlsx", ROOT / "assets" / "monyfriend-recipients.xlsx")
print("Migrated database and latest upload; installed three-column download template.")
