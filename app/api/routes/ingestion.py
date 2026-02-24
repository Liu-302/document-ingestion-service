"""API routes for document ingestion."""
import hashlib
import uuid
from pathlib import Path

from fastapi import (
    APIRouter, Depends, UploadFile, File, HTTPException,
    status, Request, Query
)
from sqlalchemy.orm import Session

from app.api.dependencies import get_api_key
from app.core.config import settings
from app.core.database import get_db
from app.core.security import limiter
from app.models.database import IngestionJob, JobStatus, SourceType
from app.models.schemas import (
    URLIngestionRequest, IngestionJobCreateResponse,
    IngestionJobResponse
)
from app.services.ingestion_service import IngestionService
from app.utils.logging import get_logger
from app.utils.validators import is_safe_url
from app.workers.tasks import process_file_upload_from_path_task, process_url_ingestion_task

router = APIRouter()
logger = get_logger(__name__)


@router.post("/upload", response_model=IngestionJobCreateResponse)
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    Upload a file for ingestion.
    
    Supported formats: PDF, TXT, HTML
    """
    request_id = str(uuid.uuid4())
    
    # Validate file extension
    from app.utils.validators import validate_file_extension
    from app.utils.filename import normalize_filename
    
    # Normalize filename to handle special characters
    original_filename = file.filename or 'unnamed_file'
    normalized_filename = normalize_filename(original_filename)
    
    allowed_extensions = ['.pdf', '.txt', '.html', '.htm']
    if not validate_file_extension(normalized_filename, allowed_extensions):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(allowed_extensions)}"
        )

    # Stream file to disk while computing hash incrementally (reduces memory pressure)
    pending_dir = Path(settings.PENDING_UPLOAD_PATH) / request_id
    pending_dir.mkdir(parents=True, exist_ok=True)
    pending_path = pending_dir / normalized_filename
    chunk_size = 8192
    sha256 = hashlib.sha256()
    file_size_mb = 0.0

    try:
        with open(pending_path, "wb") as out_file:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                sha256.update(chunk)
                out_file.write(chunk)
                file_size_mb += len(chunk) / (1024 * 1024)
                if file_size_mb > settings.MAX_FILE_SIZE_MB:
                    out_file.close()
                    pending_path.unlink(missing_ok=True)
                    pending_dir.rmdir()
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"File size exceeds maximum of {settings.MAX_FILE_SIZE_MB}MB"
                    )
    except HTTPException:
        raise
    except Exception as e:
        pending_path.unlink(missing_ok=True)
        pending_dir.rmdir()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save upload: {e}"
        )

    content_hash = sha256.hexdigest()

    # Create ingestion service
    ingestion_service = IngestionService(db)
    existing_doc = ingestion_service.check_idempotency(content_hash)

    if existing_doc:
        # Document already exists, delete pending file, create job pointing to existing document
        try:
            pending_path.unlink(missing_ok=True)
            pending_dir.rmdir()
        except OSError:
            pass
        latency_ms = getattr(request.state, 'latency_ms', None)
        logger.info(
            "Document already exists",
            request_id=request_id,
            document_id=existing_doc.id,
            content_hash=content_hash,
            latency_ms=latency_ms
        )
        job, _ = ingestion_service.create_ingestion_job(
            document_id=existing_doc.id,
            request_id=request_id
        )
        job.status = JobStatus.COMPLETED
        job.completed_at = existing_doc.ingest_time
        job.started_at = existing_doc.ingest_time
        job.is_idempotent = True
        db.commit()
        
        return IngestionJobCreateResponse(
            job_id=job.id,
            request_id=request_id,
            status=JobStatus.COMPLETED,
            message="Document already exists"
        )

    # Create document and job (use same request_id for pending path)
    document = ingestion_service.create_document(
        content_hash=content_hash,
        source_type=SourceType.FILE_UPLOAD,
        original_filename=normalized_filename,
    )
    job, _ = ingestion_service.create_ingestion_job(
        document_id=document.id,
        request_id=request_id
    )
    db.commit()

    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "File upload job created",
        request_id=request_id,
        job_id=job.id,
        document_id=document.id,
        original_filename=original_filename,
        normalized_filename=normalized_filename,
        latency_ms=latency_ms
    )

    # Queue task with file path (worker reads from disk in streaming mode)
    pending_relative = f"pending/{request_id}/{normalized_filename}"
    process_file_upload_from_path_task.delay(
        job.id, request_id, normalized_filename, pending_relative
    )
    
    return IngestionJobCreateResponse(
        job_id=job.id,
        request_id=request_id,
        status=JobStatus.PENDING,
        message="File upload job created"
    )


@router.post("/url", response_model=IngestionJobCreateResponse)
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def ingest_url(
    request: Request,
    url_request: URLIngestionRequest,
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    Ingest a document from a URL.
    
    Supported: Public web pages and PDF links.
    A job is always created immediately; the worker fetches the URL and processes it.
    Fetch failures are reported as job status FAILED, so clients always receive a job_id.
    """
    url = url_request.url

    # Validate URL safety only; no pre-fetch
    is_safe, error_msg = is_safe_url(url)
    if not is_safe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsafe URL: {error_msg}"
        )

    ingestion_service = IngestionService(db)
    job, request_id = ingestion_service.create_ingestion_job(document_id=None)
    db.commit()

    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "URL ingestion job created",
        request_id=request_id,
        job_id=job.id,
        url=url,
        latency_ms=latency_ms
    )

    process_url_ingestion_task.delay(job.id, request_id, url)

    return IngestionJobCreateResponse(
        job_id=job.id,
        request_id=request_id,
        status=JobStatus.PENDING,
        message="URL ingestion job created"
    )


@router.get("/{job_id}", response_model=IngestionJobResponse)
async def get_job_status(
    request: Request,
    job_id: int,
    include_document: bool = Query(default=False, description="Include full document details"),
    api_key: str = Depends(get_api_key),
    db: Session = Depends(get_db),
):
    """
    Get ingestion job status.
    
    By default, only returns job metadata without full document details.
    Set include_document=true to include document information (without chunks).
    """
    job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found"
        )
    
    latency_ms = getattr(request.state, 'latency_ms', None)
    logger.info(
        "Job status retrieved",
        request_id=job.request_id,
        job_id=job_id,
        status=job.status.value if hasattr(job.status, 'value') else str(job.status),
        latency_ms=latency_ms
    )
    
    # Build response manually to control what's included
    from app.models.schemas import IngestionJobResponse, DocumentResponse
    
    # Generate appropriate message based on job status and conditions
    if job.status == JobStatus.COMPLETED:
        # Check is_idempotent flag (may not exist in older DB schemas)
        try:
            is_idempotent = job.is_idempotent if hasattr(job, 'is_idempotent') else False
        except (AttributeError, KeyError):
            is_idempotent = False
        
        if is_idempotent:
            message = "Document already exists (idempotent)"
        else:
            message = "Processing completed successfully"
    elif job.status == JobStatus.PENDING:
        message = "Job is waiting to be processed"
    elif job.status == JobStatus.PROCESSING:
        message = "Job is currently being processed"
    elif job.status == JobStatus.FAILED:
        message = f"Job failed: {job.error_message}" if job.error_message else "Job failed"
    else:
        message = f"Job status: {job.status}"
    
    response = IngestionJobResponse(
        id=job.id,
        request_id=job.request_id,
        document_id=job.document_id,
        status=job.status,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error_message=job.error_message,
        message=message,
        document=None
    )
    
    # Only include document if requested, and never include chunks
    if include_document and job.document:
        doc = job.document
        response.document = DocumentResponse(
            id=doc.id,
            content_hash=doc.content_hash,
            source_type=doc.source_type,
            original_filename=doc.original_filename,
            original_url=doc.original_url,
            ingest_time=doc.ingest_time,
            parser_used=doc.parser_used,
            status=doc.status,
            error_message=doc.error_message,
            chunks=None  # Never include chunks in job status response
        )
    
    return response
