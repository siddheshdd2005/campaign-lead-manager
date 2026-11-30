from pathlib import Path

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import imports
from backend.app.campaigns import audience
from backend.app.db import SessionLocal, now
from backend.app.models import Customer, ImportBatch, ImportRow, Job
from backend.app.worker import run_once


@pytest.fixture
def upload_root(tmp_path, monkeypatch):
    monkeypatch.setattr(imports, "ROOT", tmp_path)
    (tmp_path / "data/imports").mkdir(parents=True)
    return tmp_path


def queued_validation(root):
    path = root / "data/imports/example.xlsx"
    book = Workbook()
    book.active.append(["name", "phone", "language"])
    book.active.append(["Example", "+12025550101", "en"])
    book.save(path)
    book.close()
    with SessionLocal() as db:
        batch = ImportBatch(
            filename="example.xlsx", path=str(path), user_id="test-admin", status="validating",
            mapping={"worksheet": "Sheet", "columns": {"name": 0, "phone": 1, "language": 2}},
        )
        db.add(batch)
        db.flush()
        imports.enqueue(db, "validate:" + batch.id, "validate_import", {"batch_id": batch.id})
        db.commit()
        return batch.id, path


def test_file_removed_only_by_task_after_validation_commits(upload_root):
    batch_id, path = queued_validation(upload_root)
    assert run_once()  # Validation transaction commits; cleanup has not run yet.
    assert path.exists()
    with SessionLocal() as db:
        assert db.get(ImportBatch, batch_id).status == "ready"
        assert db.scalar(select(func.count()).select_from(ImportRow)) == 1
        assert db.scalar(select(func.count()).select_from(Customer)) == 1
        cleanup = db.scalar(select(Job).where(Job.kind == "cleanup_import"))
        assert cleanup.state == "queued"
    assert run_once()
    assert not path.exists()
    with SessionLocal() as db:
        batch = db.get(ImportBatch, batch_id)
        assert batch.path == "" and batch.status == "ready"
        assert batch.filename == "example.xlsx" and batch.summary["valid"] == 1
        assert db.scalar(select(func.count()).select_from(ImportRow)) == 1
        assert audience(db, batch_id, "personal_loan", mode="simulation")["eligible"] == 1
        assert db.scalar(select(Job).where(Job.kind == "cleanup_import")).state == "done"


def test_validation_commit_failure_preserves_workbook_and_rolls_back_cleanup(upload_root, monkeypatch):
    batch_id, path = queued_validation(upload_root)
    original_commit = Session.commit
    failed = False

    def fail_validation_commit(db):
        nonlocal failed
        if not failed and any(isinstance(row, Job) and row.kind == "cleanup_import" for row in db.new):
            failed = True
            raise RuntimeError("Injected validation commit failure")
        return original_commit(db)

    monkeypatch.setattr(Session, "commit", fail_validation_commit)
    assert run_once()
    assert failed and path.exists()
    with SessionLocal() as db:
        assert db.get(ImportBatch, batch_id).status == "failed"
        assert db.scalar(select(func.count()).select_from(ImportRow)) == 0
        assert db.scalar(select(func.count()).select_from(Customer)) == 0
        assert db.scalar(select(Job).where(Job.kind == "cleanup_import")) is None


def test_validation_error_preserves_source(upload_root):
    batch_id, path = queued_validation(upload_root)
    path.write_bytes(b"not a workbook")
    assert run_once()
    assert path.exists()
    with SessionLocal() as db:
        assert db.get(ImportBatch, batch_id).status == "failed"
        assert db.scalar(select(Job).where(Job.kind == "cleanup_import")) is None


@pytest.mark.parametrize("status", ["inspecting", "awaiting_mapping", "validating", "failed"])
def test_cleanup_never_removes_unvalidated_files(upload_root, status):
    batch_id, path = queued_validation(upload_root)
    with SessionLocal() as db:
        batch = db.get(ImportBatch, batch_id)
        batch.status = status
        db.commit()
        imports.cleanup_batch_file(db, batch_id)
        db.commit()
        assert batch.path == str(path) and path.exists()


def test_unlink_failure_retries_without_failing_validated_import(upload_root, monkeypatch):
    batch_id, path = queued_validation(upload_root)
    assert run_once()
    original_unlink = Path.unlink

    def fail_unlink(self, *args, **kwargs):
        if self == path:
            raise PermissionError("Injected unlink failure")
        return original_unlink(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", fail_unlink)
        assert run_once()
    assert path.exists()
    with SessionLocal() as db:
        batch = db.get(ImportBatch, batch_id)
        assert batch.status == "ready" and batch.path == str(path)
        task = db.scalar(select(Job).where(Job.kind == "cleanup_import"))
        assert task.state == "queued" and task.attempts == 1
        task.available_at = now()
        db.commit()
    assert run_once()
    assert not path.exists()


def test_retry_handles_file_already_removed_before_cleanup_commit(upload_root):
    batch_id, path = queued_validation(upload_root)
    assert run_once()
    path.unlink()  # Crash after unlink would leave the old path in the database.
    assert run_once()
    with SessionLocal() as db:
        batch = db.get(ImportBatch, batch_id)
        assert batch.path == "" and batch.status == "ready"
        assert db.scalar(select(Job).where(Job.kind == "cleanup_import")).state == "done"


def test_cleanup_commit_failure_can_retry_without_losing_import(upload_root, monkeypatch):
    batch_id, path = queued_validation(upload_root)
    assert run_once()
    original_commit = Session.commit
    failed = False

    def fail_cleanup_commit(db):
        nonlocal failed
        if not failed and any(isinstance(row, ImportBatch) and row.path == "" for row in db.dirty):
            failed = True
            raise RuntimeError("Injected cleanup commit failure")
        return original_commit(db)

    monkeypatch.setattr(Session, "commit", fail_cleanup_commit)
    assert run_once()
    assert failed and not path.exists()
    with SessionLocal() as db:
        batch = db.get(ImportBatch, batch_id)
        assert batch.status == "ready" and batch.path == str(path)
        task = db.scalar(select(Job).where(Job.kind == "cleanup_import"))
        assert task.state == "queued"
        task.available_at = now()
        db.commit()
    assert run_once()
    with SessionLocal() as db:
        assert db.get(ImportBatch, batch_id).path == ""
        assert audience(db, batch_id, "personal_loan", mode="simulation")["eligible"] == 1


def test_cleanup_refuses_paths_outside_upload_directory(upload_root):
    batch_id, path = queued_validation(upload_root)
    assert run_once()
    outside = upload_root / "unrelated.xlsx"
    outside.write_bytes(b"unrelated data")
    with SessionLocal() as db:
        db.get(ImportBatch, batch_id).path = str(outside)
        db.commit()
    assert run_once()
    assert path.exists() and outside.read_bytes() == b"unrelated data"
    with SessionLocal() as db:
        assert db.get(ImportBatch, batch_id).status == "ready"
        assert db.scalar(select(Job).where(Job.kind == "cleanup_import")).state == "queued"
