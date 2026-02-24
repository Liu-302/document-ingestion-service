"""WebSocket routes for real-time notifications."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.orm import Session
from typing import Optional

from app.core.websocket_manager import websocket_manager, notify_job_status, notify_job_update
from app.core.database import get_db
from app.core.config import settings
from app.models.database import IngestionJob, JobStatus
from app.models.schemas import JobStatusUpdate
from app.api.dependencies import get_api_key

router = APIRouter()


import logging

from app.api.dependencies import get_api_key

@router.websocket("/ws/jobs/{request_id}", name="websocket_jobs")
async def websocket_endpoint(
    websocket: WebSocket,
    request_id: str,
    db: Session = Depends(get_db)
):
    """
    WebSocket endpoint for real-time job status updates.
    
    Args:
        websocket: WebSocket connection
        request_id: Request ID to subscribe to
        db: Database session
    """
    logger = logging.getLogger(__name__)
    logger.info(f"WebSocket connection attempt for request_id: {request_id}")
    
    # Accept the WebSocket connection first
    await websocket.accept()
    logger.info(f"WebSocket accepted for request_id: {request_id}")
    
    # Check if request_id exists in database
    job = db.query(IngestionJob).filter(IngestionJob.request_id == request_id).first()
    if not job:
        logger.warning(f"Request ID not found: {request_id}")
        await websocket.close(code=4001, reason="Request ID not found")
        return
    
    logger.info(f"Request ID found, connecting: {request_id}")
    await websocket_manager.connect(websocket, request_id)
    
    try:
        while True:
            # Keep the connection alive
            data = await websocket.receive_text()
            logger.info(f"Received message: {data}")
            
            # Optionally, send current job status on connection
            job = db.query(IngestionJob).filter(IngestionJob.request_id == request_id).first()
            if job:
                await websocket_manager.broadcast_job_status(job, request_id)
    
    except WebSocketDisconnect:
        await websocket_manager.disconnect(websocket, request_id)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await websocket_manager.disconnect(websocket, request_id)
        # Optionally notify client about the error
        await notify_job_update(
            job_id=getattr(job, 'id', None),
            status=JobStatus.FAILED,
            message=f"WebSocket connection error: {str(e)}",
            request_id=request_id
        )