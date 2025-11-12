import os
import tempfile
import logging

from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

from app.tasks.import_csv import import_products_from_csv
from app.utils.progress_tracker import get_progress, set_progress
from app.schemas import UploadResponse, ProgressResponse
from app.celery_worker import celery_app
from celery.result import AsyncResult



router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    # Save uploaded file to a temporary location
    try:
        suffix = os.path.splitext(file.filename)[1] if file.filename else ""
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, prefix="upload_", dir=tempfile.gettempdir()) as tmp:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                tmp.write(chunk)
            tmp_path = tmp.name
    except Exception as e:
        logger.exception("Failed to save upload: %s", e)
        raise HTTPException(status_code=500, detail="Failed to save uploaded file")

    # Enqueue Celery task
    task = import_products_from_csv.delay(tmp_path)
    # initialize progress
    set_progress(task.id, 0, "Queued")
    logger.info("Enqueued import task %s for file %s", task.id, tmp_path)
    return {"task_id": task.id}


@router.get("/progress/{task_id}", response_model=ProgressResponse)
def get_task_progress(task_id: str):
    # prefer Redis-stored progress
    data = get_progress(task_id)
    if data:
        return {"task_id": task_id, "percent": int(data.get("percent", 0)), "status": data.get("status", ""), "detail": data.get("detail")}

    # fallback to Celery result status
    result = AsyncResult(task_id, app=celery_app)
    status = str(result.status)
    percent = 0
    if status == "SUCCESS":
        percent = 100
    elif status == "FAILURE":
        percent = 0

    return {"task_id": task_id, "percent": percent, "status": status}
