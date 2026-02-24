"""WebSocket manager for handling real-time notifications."""
import asyncio
import json
import logging
from typing import Dict, Set, Optional
from fastapi.websockets import WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.database import IngestionJob, JobStatus
from app.models.schemas import JobStatusUpdate

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages WebSocket connections and notifications."""
    
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()
    
    async def connect(self, websocket: WebSocket, request_id: str):
        """Connect a new WebSocket client."""
        await websocket.accept()
        if request_id not in self.active_connections:
            self.active_connections[request_id] = set()
        
        self.active_connections[request_id].add(websocket)
        logger.info(f"WebSocket connected for request_id: {request_id}")
    
    async def disconnect(self, websocket: WebSocket, request_id: str):
        """Disconnect a WebSocket client."""
        if request_id in self.active_connections:
            self.active_connections[request_id].discard(websocket)
            if not self.active_connections[request_id]:
                del self.active_connections[request_id]
        
        logger.info(f"WebSocket disconnected for request_id: {request_id}")
        await websocket.close()
    
    async def broadcast_job_status(self, job: IngestionJob, request_id: str):
        """Broadcast job status update to all connected clients."""
        if request_id not in self.active_connections:
            return
        
        status_update = JobStatusUpdate(
            job_id=job.id,
            request_id=job.request_id,
            status=job.status,
            message=self._get_status_message(job),
            created_at=job.created_at.isoformat() if job.created_at else None,
            started_at=job.started_at.isoformat() if job.started_at else None,
            completed_at=job.completed_at.isoformat() if job.completed_at else None,
            error_message=job.error_message
        )
        
        message = status_update.model_dump_json()
        disconnected_sockets = []
        
        for websocket in self.active_connections[request_id]:
            try:
                await websocket.send_text(message)
            except WebSocketDisconnect:
                disconnected_sockets.append(websocket)
            except Exception as e:
                logger.error(f"Error sending WebSocket message: {e}")
                disconnected_sockets.append(websocket)
        
        # Clean up disconnected sockets
        for websocket in disconnected_sockets:
            await self.disconnect(websocket, request_id)
    
    async def broadcast_job_update(self, job_id: int, status: JobStatus, message: str, request_id: str):
        """Broadcast a job update to all connected clients."""
        if request_id not in self.active_connections:
            return
        
        status_update = JobStatusUpdate(
            job_id=job_id,
            request_id=request_id,
            status=status,
            message=message
        )
        
        message = status_update.model_dump_json()
        disconnected_sockets = []
        
        for websocket in self.active_connections[request_id]:
            try:
                await websocket.send_text(message)
            except WebSocketDisconnect:
                disconnected_sockets.append(websocket)
            except Exception as e:
                logger.error(f"Error sending WebSocket message: {e}")
                disconnected_sockets.append(websocket)
        
        # Clean up disconnected sockets
        for websocket in disconnected_sockets:
            await self.disconnect(websocket, request_id)
    
    def _get_status_message(self, job: IngestionJob) -> str:
        """Get a human-readable message for the job status."""
        if job.status == JobStatus.COMPLETED:
            return "Processing completed successfully"
        elif job.status == JobStatus.FAILED:
            return f"Job failed: {job.error_message}" if job.error_message else "Job failed"
        elif job.status == JobStatus.PROCESSING:
            return "Job is currently being processed"
        elif job.status == JobStatus.PENDING:
            return "Job is waiting to be processed"
        else:
            return f"Job status: {job.status}"


# Global WebSocket manager instance
websocket_manager = WebSocketManager()


async def notify_job_status(job_id: int, status: JobStatus, message: str = "", request_id: str = ""):
    """Notify all connected clients about job status update."""
    async with SessionLocal() as db:
        job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
        if job:
            await websocket_manager.broadcast_job_status(job, job.request_id)
        elif request_id:
            await websocket_manager.broadcast_job_update(job_id, status, message, request_id)


async def notify_job_update(job_id: int, status: JobStatus, message: str, request_id: str):
    """Notify all connected clients about job update."""
    await websocket_manager.broadcast_job_update(job_id, status, message, request_id)