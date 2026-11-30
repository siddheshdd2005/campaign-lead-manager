import zipfile
from collections import Counter
from pathlib import Path
from unicodedata import normalize

import phonenumbers
from openpyxl import load_workbook
from sqlalchemy import delete, select

from .config import ROOT, settings
from .models import Customer, ImportBatch, ImportRow, Job


def enqueue(db, key, kind, payload):
    if not db.scalar(select(Job.id).where(Job.dedupe_key == key)):
        db.add(Job(dedupe_key=key, kind=kind, payload=payload))


def phone_number(raw):
    if isinstance(raw, float):
        if not raw.is_integer():
            raise ValueError("Invalid number; use a text cell.")
        raw = int(raw)
    value = str(raw or "").strip()
    if not value or any(c in value for c in [";", ",", "/", "\n"]):
        raise ValueError("Missing or multiple phone numbers.")
    if value.isdigit() and len(value) == 12 and value.startswith("91"):
        value = "+" + value
    try:
        parsed = phonenumbers.parse(value, "IN")
        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("Invalid phone number.")
        return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.NumberParseException:
        raise ValueError("Invalid phone number.")


def language(raw):
    value = str(raw or "").strip().casefold()
    if not value:
        return ""
    if value in ["en", "english", "eng", "अंग्रेज़ी", "अंग्रेजी"]:
        return "en"
    if value in ["hi", "hindi", "हिंदी", "हिन्दी"]:
        return "hi"
    raise ValueError("Language must be English or Hindi.")


def customer_name(raw):
    if not isinstance(raw, str):
        raise ValueError("Invalid value in name field: a non-empty text name is required.")
    value = " ".join(normalize("NFKC", raw).split())
    if not value or len(value) > 200 or not any(c.isalpha() for c in value):
        raise ValueError("Invalid value in name field: enter a name of 1–200 characters.")
    return value, value.casefold()


def workbook(path):
    with zipfile.ZipFile(path) as archive:
        if sum(x.file_size for x in archive.infolist()) > 60 * 1024 * 1024:
            raise ValueError("Expanded workbook exceeds 60 MB.")
        if len(archive.infolist()) > 2000:
            raise ValueError("Workbook has too many components.")
    return load_workbook(path, read_only=True, data_only=False, keep_links=False)


def inspect_batch(db, batch_id):
    batch = db.get(ImportBatch, batch_id)
    book = workbook(batch.path)
    result = {}
    try:
        for sheet in book:
            headers = next(sheet.iter_rows(max_row=1, values_only=True), ())
            if len(headers) > 100:
                raise ValueError("Limit spreadsheets to 100 columns.")
            result[sheet.title] = [str(x or "").strip() for x in headers]
    finally:
        book.close()
    batch.worksheets = result
    batch.status = "awaiting_mapping"


def validate_batch(db, batch_id):
    batch = db.get(ImportBatch, batch_id)
    config = batch.mapping
    book = workbook(batch.path)
    sheet = book[config["worksheet"]]
    db.execute(delete(ImportRow).where(ImportRow.batch_id == batch.id))
    counts = {"total": 0, "valid": 0, "invalid": 0, "duplicates": 0}
    seen = set()
    parsed = []
    name_counts = Counter()
    columns = config["columns"]

    def cell(cells, key):
        index = columns.get(key)
        if index is None or index == "":
            return None
        value = cells[int(index)] if int(index) < len(cells) else None
        if value and value.data_type == "f":
            raise ValueError("Formulas are not accepted in mapped fields.")
        return value.value if value else None

    try:
        for row_number, cells in enumerate(sheet.iter_rows(min_row=2), 2):
            if all(c.value is None for c in cells):
                continue
            counts["total"] += 1
            if counts["total"] > settings.max_import_rows:
                raise ValueError(f"Import limit is {settings.max_import_rows} rows.")
            record = ImportRow(batch_id=batch.id, row_number=row_number)
            errors = []
            name_key = ""
            try:
                raw_name = cell(cells, "name")
                record.name = str(raw_name if raw_name is not None else "").strip()[:200]
                record.name, name_key = customer_name(raw_name)
                name_counts[name_key] += 1
            except ValueError as exc:
                reason = str(exc)
                if "name field" not in reason:
                    reason = "Invalid value in name field: " + reason
                errors.append(reason)
            try:
                record.phone = phone_number(cell(cells, "phone"))
            except ValueError as exc:
                errors.append(str(exc))
            try:
                record.language = language(cell(cells, "language"))
            except ValueError as exc:
                errors.append(str(exc))
            parsed.append((record, name_key, errors))

        # Count the whole worksheet before creating customers. All occurrences,
        # including the first row of a repeated name, must remain excluded.
        for record, name_key, errors in parsed:
            if name_key and name_counts[name_key] > 1:
                errors.insert(0, "Repeating name in this import.")
            duplicate_phone = bool(record.phone and record.phone in seen)
            if duplicate_phone:
                record.reason = "Duplicate phone number in this import."
            if errors:
                record.reason = " ".join(errors + ([record.reason] if duplicate_phone else []))
                counts["invalid"] += 1
            elif duplicate_phone:
                counts["duplicates"] += 1
            else:
                seen.add(record.phone)
                customer = db.scalar(select(Customer).where(Customer.phone == record.phone))
                if not customer:
                    customer = Customer(
                        phone=record.phone, name=record.name, language=record.language or "en"
                    )
                    db.add(customer)
                    db.flush()
                elif not customer.name:
                    customer.name = record.name
                record.customer_id = customer.id
                counts["valid"] += 1
            db.add(record)
        batch.summary = counts
        batch.status = "ready"
        # The worker can only see this task after the validated rows and ready
        # status commit. Never remove the source workbook in this transaction.
        enqueue(db, "cleanup-import:" + batch.id, "cleanup_import", {"batch_id": batch.id})
    finally:
        book.close()


def cleanup_batch_file(db, batch_id):
    batch = db.get(ImportBatch, batch_id)
    if not batch or batch.status != "ready" or not batch.path:
        return
    path = Path(batch.path)
    directory = (ROOT / "data/imports").resolve()
    if path.parent.resolve() != directory or path.suffix.lower() != ".xlsx":
        raise ValueError("Refusing to remove a workbook outside the import directory.")
    # Missing files are harmless on retry after a crash between unlink and commit.
    path.unlink(missing_ok=True)
    batch.path = ""
