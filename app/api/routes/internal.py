"""Internal API routes (for worker-to-API communication)."""
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.websocket_manager import websocket_manager
from app.models.database import IngestionJob, JobStatus

router = APIRouter()


class NotifyJobStatusRequest(BaseModel):
    """Request body for job status notification."""
    job_id: int
    request_id: str
    status: str
    message: str = ""


def verify_internal_key(x_internal_key: str = Header(..., alias="X-Internal-Key")):
    """Verify internal API key for worker callbacks."""
    if x_internal_key != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid internal key")
    return x_internal_key


@router.post("/notify-job-status")
async def notify_job_status_endpoint(
    body: NotifyJobStatusRequest,
    _: str = Depends(verify_internal_key),
    db: Session = Depends(get_db),
):
    """
    Internal endpoint for worker to trigger WebSocket broadcast.
    Called by Celery worker when job status changes.
    """
    job = db.query(IngestionJob).filter(IngestionJob.id == body.job_id).first()
    if job:
        await websocket_manager.broadcast_job_status(job, job.request_id)
    else:
        try:
            status_enum = JobStatus(body.status)
        except ValueError:
            status_enum = JobStatus.PROCESSING
        await websocket_manager.broadcast_job_update(
            body.job_id, status_enum, body.message or body.status, body.request_id
        )
    return {"ok": True}
