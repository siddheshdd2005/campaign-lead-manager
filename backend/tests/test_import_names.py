from datetime import datetime

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select

from backend.app.campaigns import audience
from backend.app.db import SessionLocal
from backend.app.imports import customer_name, validate_batch
from backend.app.models import Customer, ImportBatch, ImportRow, Recipient
from backend.app.worker import run_once
from backend.tests.test_application import import_batch


def validate_rows(tmp_path, rows, columns=None):
    path = tmp_path / "names.xlsx"
    book = Workbook()
    book.active.append(["name", "phone", "language"])
    for row in rows:
        book.active.append(row)
    book.save(path)
    book.close()
    with SessionLocal() as db:
        batch = ImportBatch(
            filename=path.name, path=str(path), user_id="test-admin", status="validating",
            mapping={"worksheet": "Sheet", "columns": columns or {"name": 0, "phone": 1, "language": 2}},
        )
        db.add(batch)
        db.flush()
        validate_batch(db, batch.id)
        db.commit()
        return batch.id


@pytest.mark.parametrize("raw", [None, "", " \t\n ", 123, 0, True, datetime(2026, 1, 1), "12345", "---", "A" * 201])
def test_invalid_names_are_excluded_without_creating_customers(tmp_path, raw):
    batch_id = validate_rows(tmp_path, [[raw, "+12025550101", "en"]])
    with SessionLocal() as db:
        batch = db.get(ImportBatch, batch_id)
        row = db.scalar(select(ImportRow))
        assert batch.status == "ready" and batch.summary == {"total": 1, "valid": 0, "invalid": 1, "duplicates": 0}
        assert "Invalid value in name field" in row.reason and not row.customer_id
        assert db.scalar(select(func.count()).select_from(Customer)) == 0
        assert audience(db, batch_id, "home_loan", mode="simulation")["eligible"] == 0


@pytest.mark.parametrize("names", [
    ("SHINDE DEEPAK RAMESH", "shinde deepak ramesh"),
    ("Deepak  Shinde", " Deepak\tShinde "),
    ("Ｄｅｅｐａｋ", "Deepak"),
    ("दीपक शिंदे", "दीपक  शिंदे"),
])
def test_all_occurrences_of_normalized_repeating_names_are_excluded(tmp_path, names):
    batch_id = validate_rows(tmp_path, [
        [names[0], "+12025550101", "en"],
        ["Unique Person", "+12025550102", "en"],
        [names[1], "+12025550103", "hi"],
    ])
    with SessionLocal() as db:
        rows = db.scalars(select(ImportRow).order_by(ImportRow.row_number)).all()
        assert [r.row_number for r in rows if r.reason == "Repeating name in this import."] == [2, 4]
        assert all(not r.customer_id for r in [rows[0], rows[2]])
        assert db.get(ImportBatch, batch_id).summary == {"total": 3, "valid": 1, "invalid": 2, "duplicates": 0}
        assert db.scalar(select(func.count()).select_from(Customer)) == 1


@pytest.mark.parametrize("raw", ["A", "O’Connor", "Anne-Marie", "आर. पाटील", "李明", "Customer 101"])
def test_valid_international_names(raw):
    assert customer_name(raw)[0] == raw


def test_repetition_is_found_after_first_hundred_rows_and_bad_phone(tmp_path):
    rows = [["Repeated Name", "123", "en"]]
    rows.extend([[f"Unique Person {i}", f"+9198765{i:05d}", "en"] for i in range(120)])
    rows.append(["repeated name", "+12025550103", "en"])
    batch_id = validate_rows(tmp_path, rows)
    with SessionLocal() as db:
        result = audience(db, batch_id, "home_loan", mode="simulation")
        assert result["eligible"] == 120 and result["excluded_count"] == 2
        assert all("Repeating name" in r["reason"] for r in result["excluded"])
        assert "Invalid phone number" in result["excluded"][0]["reason"]


def test_missing_name_mapping_is_excluded_even_for_existing_named_customer(tmp_path):
    with SessionLocal() as db:
        db.add(Customer(id="existing", phone="+12025550101", name="Existing Name", suppressed=True))
        db.commit()
    batch_id = validate_rows(tmp_path, [["Correct Name", "+12025550101", "en"]], columns={"phone": 1})
    with SessionLocal() as db:
        assert db.get(Customer, "existing").name == "Existing Name"
        assert db.get(Customer, "existing").suppressed
        assert "Invalid value in name field" in audience(db, batch_id, "home_loan", mode="simulation")["excluded"][0]["reason"]


def test_invalid_names_never_change_existing_customer_or_old_import(tmp_path):
    old_id = validate_rows(tmp_path, [["Original Name", "+12025550101", "en"]])
    with SessionLocal() as db:
        customer = db.scalar(select(Customer))
        customer.suppressed = True
        db.commit()
        customer_id = customer.id
    new_id = validate_rows(tmp_path, [
        ["Repeated Name", "+12025550101", "en"],
        ["repeated name", "+12025550102", "en"],
    ])
    with SessionLocal() as db:
        assert db.get(Customer, customer_id).name == "Original Name"
        assert db.get(Customer, customer_id).suppressed
        assert db.get(ImportBatch, old_id).summary["valid"] == 1
        assert db.get(ImportBatch, new_id).summary["valid"] == 0
        assert db.scalar(select(func.count()).select_from(Customer)) == 1


def test_same_name_in_separate_uploads_is_not_an_exception(tmp_path):
    first = validate_rows(tmp_path, [["Same Name", "+12025550101", "en"]])
    second = validate_rows(tmp_path, [["Same Name", "+12025550102", "en"]])
    with SessionLocal() as db:
        assert db.get(ImportBatch, first).summary["valid"] == 1
        assert db.get(ImportBatch, second).summary["valid"] == 1


def test_formula_name_has_name_specific_reason(tmp_path):
    batch_id = validate_rows(tmp_path, [['="Example"', "+12025550101", "en"]])
    with SessionLocal() as db:
        reason = audience(db, batch_id, "home_loan", mode="simulation")["excluded"][0]["reason"]
        assert "Invalid value in name field" in reason and "Formulas" in reason


def test_invalid_first_row_does_not_block_valid_row_for_same_phone(tmp_path):
    batch_id = validate_rows(tmp_path, [[None, "+12025550101", "en"], ["Valid Name", "+12025550101", "en"]])
    with SessionLocal() as db:
        result = audience(db, batch_id, "home_loan", mode="simulation")
        assert result["eligible"] == 1 and result["excluded_count"] == 1


def test_campaign_preview_export_and_existing_accept_exclusions_option(client):
    batch_id = import_batch(client, [
        ["Repeated Name", "+12025550101", "en"],
        ["repeated name", "+12025550102", "en"],
        [None, "+12025550103", "hi"],
        ["Eligible Person", "+12025550104", "en"],
    ])
    detail = client.get("/api/imports/" + batch_id).json()
    assert detail["summary"]["valid"] == 1 and detail["summary"]["invalid"] == 3
    request = {"batch_id": batch_id, "campaign_key": "home_loan", "mode": "simulation"}
    preview = client.post("/api/campaigns/preview", json=request).json()
    assert preview["eligible"] == 1 and preview["excluded_count"] == 3
    assert [r["row_number"] for r in preview["excluded"]] == [2, 3, 4]
    report = client.get("/api/reports/exclusions.csv", params=request)
    assert report.status_code == 200 and report.text.count("Repeating name in this import.") == 2
    assert "Invalid value in name field" in report.text
    launch = {**request, "preview_hash": preview["preview_hash"], "launch_key": "names-exclusions-test"}
    assert client.post("/api/campaigns", json=launch).status_code == 400
    response = client.post("/api/campaigns", json={**launch, "accept_exclusions": True})
    assert response.status_code == 200, response.text
    while run_once():
        pass
    with SessionLocal() as db:
        recipients = db.scalars(select(Recipient).where(Recipient.campaign_id == response.json()["id"])).all()
        assert len(recipients) == 1
        assert db.get(Customer, recipients[0].customer_id).phone == "+12025550104"
