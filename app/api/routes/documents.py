"""API routes for document retrieval."""
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session
from typing import Optional

from app.api.dependencies import get_api_key
from app.core.database import get_db
from app.models.database import Document, DocumentStatus, SourceType
from app.models.schemas import (
    DocumentResponse, DocumentListResponse, DocumentChunkResponse
)
from app.utils.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    request: Request,
    document_id: int,
    include_chunks: bool = Query(default=False, description="Include document chunks"),
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    Get document details by ID.
    When include_chunks=False, chunks are not loaded (avoids huge responses and client hangs).
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "Document retrieved",
        document_id=document_id,
        include_chunks=include_chunks,
        latency_ms=latency_ms
    )
    
    if include_chunks:
        chunks = [
            DocumentChunkResponse.model_validate(chunk)
            for chunk in sorted(document.chunks, key=lambda c: c.chunk_index)
        ]
    else:
        chunks = None
    
    return DocumentResponse(
        id=document.id,
        content_hash=document.content_hash,
        source_type=document.source_type,
        original_filename=document.original_filename,
        original_url=document.original_url,
        ingest_time=document.ingest_time,
        parser_used=document.parser_used,
        status=document.status,
        error_message=document.error_message,
        chunks=chunks,
    )


@router.get("/", response_model=DocumentListResponse)
async def list_documents(
    request: Request,
    source_type: Optional[SourceType] = Query(None, description="Filter by source type"),
    status: Optional[DocumentStatus] = Query(None, description="Filter by status"),
    limit: int = Query(10, ge=1, le=100, description="Number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    List documents with optional filters.
    
    This endpoint never includes document chunks in the response.
    Use GET /documents/{id}/chunks to retrieve chunks separately.
    """
    query = db.query(Document)
    
    # Apply filters
    if source_type:
        query = query.filter(Document.source_type == source_type)
    if status:
        query = query.filter(Document.status == status)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    documents = query.order_by(Document.ingest_time.desc()).offset(offset).limit(limit).all()
    
    # Build response manually to exclude chunks
    doc_responses = []
    for doc in documents:
        doc_responses.append(DocumentResponse(
            id=doc.id,
            content_hash=doc.content_hash,
            source_type=doc.source_type,
            original_filename=doc.original_filename,
            original_url=doc.original_url,
            ingest_time=doc.ingest_time,
            parser_used=doc.parser_used,
            status=doc.status,
            error_message=doc.error_message,
            chunks=None  # Explicitly exclude chunks
        ))
    
    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "Documents listed",
        total=total,
        limit=limit,
        offset=offset,
        source_type=source_type.value if source_type else None,
        status=status.value if status else None,
        latency_ms=latency_ms
    )
    
    return DocumentListResponse(
        total=total,
        limit=limit,
        offset=offset,
        documents=doc_responses
    )


@router.get("/{document_id}/chunks", response_model=list[DocumentChunkResponse])
async def get_document_chunks(
    request: Request,
    document_id: int,
    limit: int = Query(default=1000, ge=1, le=10000, description="Maximum number of chunks to return"),
    offset: int = Query(default=0, ge=0, description="Offset for pagination"),
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    Get chunks for a document with pagination.
    Default limit is 1000 to avoid huge responses that can hang PowerShell's ConvertFrom-Json.
    Use offset and limit to paginate through large documents.
    """
    document = db.query(Document).filter(Document.id == document_id).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    # Load chunks and sort by index
    chunks = sorted(document.chunks, key=lambda x: x.chunk_index)
    
    # Apply pagination
    paginated_chunks = chunks[offset:offset + limit]
    
    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "Document chunks retrieved",
        document_id=document_id,
        chunks_returned=len(paginated_chunks),
        total_chunks=len(chunks),
        limit=limit,
        offset=offset,
        latency_ms=latency_ms
    )
    
    return [DocumentChunkResponse.model_validate(chunk) for chunk in paginated_chunks]
