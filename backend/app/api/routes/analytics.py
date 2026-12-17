"""Spreadsheet upload and calculated sales metrics."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user, require_admin
from app.db.models import User
from app.db.session import get_db
from app.services.analytics import AnalysisError
from app.services.audit import record
from app.services.datasets import analyze_dataset, dataset_payload, get_dataset, list_datasets, save_dataset

router = APIRouter(prefix="/analytics", tags=["analytics"])


class AnalyzeRequest(BaseModel):
    dataset_id: str | None = None


@router.post("/upload", status_code=201)
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    data = await file.read(get_settings().max_upload_bytes + 1)
    try:
        dataset = save_dataset(db, user, file.filename or "sales.csv", data)
    except AnalysisError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    record(db, "dataset_upload", dataset.id, dataset.filename, user.id)
    return dataset_payload(dataset)


@router.get("/datasets")
def get_datasets(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict]:
    return [dataset_payload(dataset) for dataset in list_datasets(db, user)]


@router.post("/analyze")
def analyze(
    body: AnalyzeRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    dataset = get_dataset(db, user, body.dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    try:
        result = analyze_dataset(dataset)
    except AnalysisError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    result["dataset_id"] = dataset.id
    return result
