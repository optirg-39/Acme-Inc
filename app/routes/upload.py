# import os
# import tempfile
# import logging

# from fastapi import APIRouter, UploadFile, File, HTTPException
# from fastapi.responses import JSONResponse

# from app.tasks.import_csv import import_products_from_csv
# from app.utils.progress_tracker import get_progress, set_progress
# from app.schemas import UploadResponse, ProgressResponse
# from app.celery_worker import celery_app
# from celery.result import AsyncResult



# router = APIRouter()
# logger = logging.getLogger(__name__)


# @router.post("/upload", response_model=UploadResponse)
# async def upload_file(file: UploadFile = File(...)):
#     # Save uploaded file to a temporary location
#     try:
#         suffix = os.path.splitext(file.filename)[1] if file.filename else ""
#         with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, prefix="upload_", dir=tempfile.gettempdir()) as tmp:
#             while True:
#                 chunk = await file.read(1024 * 1024)
#                 if not chunk:
#                     break
#                 tmp.write(chunk)
#             tmp_path = tmp.name
#     except Exception as e:
#         logger.exception("Failed to save upload: %s", e)
#         raise HTTPException(status_code=500, detail="Failed to save uploaded file")

#     # Enqueue Celery task
#     task = import_products_from_csv.delay(tmp_path)
#     # initialize progress
#     set_progress(task.id, 0, "Queued")
#     logger.info("Enqueued import task %s for file %s", task.id, tmp_path)
#     return {"task_id": task.id}


# @router.get("/progress/{task_id}", response_model=ProgressResponse)
# def get_task_progress(task_id: str):
#     # prefer Redis-stored progress
#     data = get_progress(task_id)
#     if data:
#         return {"task_id": task_id, "percent": int(data.get("percent", 0)), "status": data.get("status", ""), "detail": data.get("detail")}

#     # fallback to Celery result status
#     result = AsyncResult(task_id, app=celery_app)
#     status = str(result.status)
#     percent = 0
#     if status == "SUCCESS":
#         percent = 100
#     elif status == "FAILURE":
#         percent = 0

#     return {"task_id": task_id, "percent": percent, "status": status}



import os
import tempfile
import logging
from fastapi import APIRouter, UploadFile, File, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from app.tasks.import_csv import import_products_from_csv
from app.utils.progress_tracker import get_progress
from app.schemas import UploadResponse, ProgressResponse
from app.celery_worker import celery_app
from celery.result import AsyncResult
import asyncio
import json

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/post/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """Handle file upload and queue import task"""
    
    # Validate file type
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are allowed")
    
    try:
        # Save uploaded file to temporary location
        suffix = os.path.splitext(file.filename)[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, prefix="upload_", dir=tempfile.gettempdir()) as tmp:
            while True:
                chunk = await file.read(1024 * 1024)  # 1MB chunks
                if not chunk:
                    break
                tmp.write(chunk)
            tmp_path = tmp.name
        
        logger.info(f"File saved to {tmp_path}")
        
        # Enqueue Celery task
        task = import_products_from_csv.delay(tmp_path)
        
        logger.info(f"Task queued: {task.id}")
        
        return {"task_id": task.id}
        
    except Exception as e:
        logger.exception(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to upload file: {str(e)}")


@router.get("/progress/{task_id}", response_model=ProgressResponse)
def get_task_progress(task_id: str):
    """Get task progress (polling endpoint - fallback)"""
    try:
        # Try to get progress from Redis first
        data = get_progress(task_id)
        
        if data:
            return {
                "task_id": task_id,
                "percent": int(data.get("percent", 0)),
                "status": data.get("status", ""),
                "detail": data.get("detail")
            }
        
        # Fallback to Celery result status
        result = AsyncResult(task_id, app=celery_app)
        status = str(result.status)
        percent = 0
        
        if status == "SUCCESS":
            percent = 100
            status = "Completed"
        elif status == "FAILURE":
            percent = 0
            status = "Failed"
        elif status == "PENDING":
            status = "Queued"
        elif status == "STARTED":
            status = "Processing"
        
        return {
            "task_id": task_id,
            "percent": percent,
            "status": status,
            "detail": None
        }
        
    except Exception as e:
        logger.exception(f"Failed to get progress: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/progress/stream/{task_id}")
async def stream_progress(task_id: str, request: Request):
    """Server-Sent Events endpoint for real-time progress updates"""
    
    async def event_generator():
        """Generate SSE events"""
        try:
            while True:
                # Check if client disconnected
                if await request.is_disconnected():
                    logger.info(f"Client disconnected for task {task_id}")
                    break
                
                # Get progress from Redis
                data = get_progress(task_id)
                
                if data:
                    percent = int(data.get("percent", 0))
                    status = data.get("status", "Processing")
                    detail = data.get("detail")
                    
                    # Send progress update
                    yield f"data: {json.dumps({'task_id': task_id, 'percent': percent, 'status': status, 'detail': detail})}\n\n"
                    
                    # Stop streaming if completed or failed
                    if status in ["Completed", "Failed"]:
                        logger.info(f"Task {task_id} finished with status: {status}")
                        break
                else:
                    # Check Celery task status as fallback
                    result = AsyncResult(task_id, app=celery_app)
                    status = str(result.status)
                    
                    if status == "SUCCESS":
                        yield f"data: {json.dumps({'task_id': task_id, 'percent': 100, 'status': 'Completed', 'detail': None})}\n\n"
                        break
                    elif status == "FAILURE":
                        error_msg = str(result.info) if result.info else "Unknown error"
                        yield f"data: {json.dumps({'task_id': task_id, 'percent': 0, 'status': 'Failed', 'detail': error_msg})}\n\n"
                        break
                    else:
                        yield f"data: {json.dumps({'task_id': task_id, 'percent': 0, 'status': 'Queued', 'detail': None})}\n\n"
                
                # Wait before next update
                await asyncio.sleep(0.5)  # Update every 500ms
                
        except asyncio.CancelledError:
            logger.info(f"SSE stream cancelled for task {task_id}")
        except Exception as e:
            logger.exception(f"SSE stream error: {e}")
            yield f"data: {json.dumps({'task_id': task_id, 'percent': 0, 'status': 'Failed', 'detail': str(e)})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )