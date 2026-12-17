"""Uploaded spreadsheets stay on disk. Metrics are calculated again on each request."""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Dataset, User
from app.services.analytics import AnalysisError, analyze_frame, load_table
from app.services.documents import safe_filename
from app.services.extract import FileTypeError, sniff


def _can_read(user: User, dataset: Dataset) -> bool:
    return user.role == "admin" or dataset.owner_id == user.id


def list_datasets(db: Session, user: User) -> list[Dataset]:
    rows = db.scalars(select(Dataset).order_by(Dataset.created_at.desc())).all()
    return [dataset for dataset in rows if _can_read(user, dataset)]


def get_dataset(db: Session, user: User, dataset_id: str | None) -> Dataset | None:
    if dataset_id:
        dataset = db.get(Dataset, dataset_id)
        if dataset is None or not _can_read(user, dataset):
            return None
        return dataset
    rows = db.scalars(
        select(Dataset).where(Dataset.owner_id == user.id).order_by(Dataset.created_at.desc())
    ).all()
    return rows[0] if rows else None


def save_dataset(db: Session, user: User, filename: str, data: bytes) -> Dataset:
    settings = get_settings()
    if not data:
        raise AnalysisError("The file is empty")
    if len(data) > settings.max_upload_bytes:
        raise AnalysisError("File is larger than 20 MB", 413)
    try:
        kind = sniff(filename, data, {".csv", ".xlsx"})
    except FileTypeError as exc:
        raise AnalysisError(exc.detail, 415) from exc
    frame = load_table(f"file.{kind}", data)
    # Validate early so a bad sheet is not stored.
    analyze_frame(frame)
    dataset = Dataset(
        owner_id=user.id,
        filename=safe_filename(filename),
        stored_path="",
        row_count=int(len(frame)),
        columns=list(frame.columns),
    )
    db.add(dataset)
    db.flush()
    root = Path(settings.data_dir).resolve()
    path = (root / "datasets" / dataset.id / safe_filename(filename)).resolve()
    if not path.is_relative_to(root):
        raise AnalysisError("Invalid file name", 400)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    dataset.stored_path = str(path)
    db.commit()
    db.refresh(dataset)
    return dataset


def analyze_dataset(dataset: Dataset) -> dict:
    path = Path(dataset.stored_path)
    if not path.is_file():
        raise AnalysisError("The uploaded file is missing", 422)
    frame = load_table(dataset.filename, path.read_bytes())
    return analyze_frame(frame)


def dataset_payload(dataset: Dataset) -> dict:
    return {
        "id": dataset.id,
        "filename": dataset.filename,
        "row_count": dataset.row_count,
        "columns": dataset.columns,
        "created_at": dataset.created_at.isoformat(),
    }
