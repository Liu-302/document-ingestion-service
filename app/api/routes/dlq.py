"""API routes for Dead Letter Queue."""
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import Optional

from app.api.dependencies import get_api_key
from app.core.database import get_db
from app.models.database import DeadLetterQueue
from app.models.schemas import (
    DeadLetterQueueResponse, DeadLetterQueueListResponse
)
from app.utils.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get("/", response_model=DeadLetterQueueListResponse)
async def list_dlq_entries(
    request: Request,
    resolved: Optional[bool] = Query(default=None, description="Filter by resolved status"),
    limit: int = Query(default=20, ge=1, le=100, description="Maximum number of entries to return"),
    offset: int = Query(default=0, ge=0, description="Number of entries to skip"),
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    List Dead Letter Queue entries.
    
    Returns entries that failed after maximum retries, ordered by creation time (newest first).
    """
    query = db.query(DeadLetterQueue)
    
    if resolved is not None:
        query = query.filter(DeadLetterQueue.resolved == resolved)
    
    total = query.count()
    
    entries = query.order_by(desc(DeadLetterQueue.created_at)).offset(offset).limit(limit).all()
    
    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "DLQ entries listed",
        total=total,
        limit=limit,
        offset=offset,
        resolved=resolved,
        latency_ms=latency_ms
    )
    
    return DeadLetterQueueListResponse(
        total=total,
        limit=limit,
        offset=offset,
        entries=[DeadLetterQueueResponse.model_validate(entry) for entry in entries]
    )


@router.get("/{dlq_id}", response_model=DeadLetterQueueResponse)
async def get_dlq_entry(
    request: Request,
    dlq_id: int,
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    Get a specific Dead Letter Queue entry by ID.
    """
    entry = db.query(DeadLetterQueue).filter(DeadLetterQueue.id == dlq_id).first()
    
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dead Letter Queue entry not found"
        )
    
    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "DLQ entry retrieved",
        dlq_id=dlq_id,
        job_id=entry.job_id,
        latency_ms=latency_ms
    )
    
    return DeadLetterQueueResponse.model_validate(entry)


@router.post("/{dlq_id}/resolve", response_model=DeadLetterQueueResponse)
async def resolve_dlq_entry(
    request: Request,
    dlq_id: int,
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    Mark a Dead Letter Queue entry as resolved.
    
    This is useful for tracking which failures have been reviewed or fixed.
    """
    entry = db.query(DeadLetterQueue).filter(DeadLetterQueue.id == dlq_id).first()
    
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dead Letter Queue entry not found"
        )
    
    if entry.resolved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Entry is already resolved"
        )
    
    from datetime import datetime
    entry.resolved = True
    entry.resolved_at = datetime.utcnow()
    db.commit()
    db.refresh(entry)
    
    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "DLQ entry resolved",
        dlq_id=dlq_id,
        job_id=entry.job_id,
        request_id=entry.request_id,
        latency_ms=latency_ms
    )
    
    return DeadLetterQueueResponse.model_validate(entry)
