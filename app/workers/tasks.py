"""Celery tasks for async document processing."""
import io
import json
import logging
import time
import traceback
from datetime import datetime
from pathlib import Path

import httpx
from celery import Task
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.database import DeadLetterQueue, DocumentStatus, IngestionJob, JobStatus
from app.services.ingestion_service import IngestionService
from app.utils.logging import get_logger
from app.utils.notification_client import notify_job_status_http
from app.utils.url_normalizer import normalize_sec_url
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


class DatabaseTask(Task):
    """Base task class with database session management."""
    _db = None

    @property
    def db(self) -> Session:
        """Get database session."""
        if self._db is None:
            self._db = SessionLocal()
        return self._db


def add_to_dlq(
    db: Session,
    job_id: int,
    request_id: str,
    task_name: str,
    task_args: dict,
    error_message: str,
    retry_count: int
):
    """
    Add a failed task to the Dead Letter Queue.
    
    Args:
        db: Database session
        job_id: Ingestion job ID
        request_id: Request ID
        task_name: Name of the task (e.g., "process_file_upload_task")
        task_args: Task arguments as dictionary
        error_message: Error message
        retry_count: Number of retries attempted
    """
    try:
        dlq_entry = DeadLetterQueue(
            job_id=job_id,
            request_id=request_id,
            task_name=task_name,
            task_args=json.dumps(task_args) if task_args else None,
            error_message=error_message,
            error_traceback=traceback.format_exc(),
            retry_count=retry_count,
            resolved=False
        )
        db.add(dlq_entry)
        db.commit()
        
        logger.error(
            "Task added to Dead Letter Queue",
            job_id=job_id,
            request_id=request_id,
            task_name=task_name,
            retry_count=retry_count
        )
    except Exception as e:
        logger.error(
            "Failed to add task to DLQ",
            job_id=job_id,
            request_id=request_id,
            error=str(e),
            exc_info=True
        )
        db.rollback()


@celery_app.task(bind=True, base=DatabaseTask, max_retries=3)
def process_file_upload_from_path_task(
    self,
    job_id: int,
    request_id: str,
    filename: str,
    pending_relative_path: str
):
    """
    Process file upload from disk path (streaming - reads file in chunks, reduces memory pressure).
    
    Args:
        job_id: Ingestion job ID
        request_id: Request ID
        filename: Original filename
        pending_relative_path: Path relative to PENDING_UPLOAD_PATH, e.g. "pending/{request_id}/{filename}"
    """
    db = self.db
    task_start_time = time.time()
    full_path = Path(settings.PENDING_UPLOAD_PATH) / request_id / filename
    try:
        job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
        if not job:
            logger.error("Job not found", job_id=job_id, request_id=request_id)
            return

        if not full_path.exists():
            raise FileNotFoundError(f"Pending file not found: {full_path}")

        job.status = JobStatus.PROCESSING
        job.started_at = datetime.utcnow()
        db.commit()

        logger.info(
            "Processing file upload (streaming from path)",
            job_id=job_id,
            request_id=request_id,
            document_id=job.document_id,
            filename=filename
        )

        notify_job_status_http(job.id, job.request_id, JobStatus.PROCESSING, "Job started processing")

        # Read from disk in streaming mode (file handle, not full content in memory)
        with open(full_path, "rb") as f:
            file_obj = io.BytesIO(f.read())  # PDF/HTML parsers need seek; we read once then stream in service

        # For true streaming we'd pass the file handle, but parse_file_streaming needs seek.
        # Reading once here is still better than passing 50MB base64 through Redis.
        ingestion_service = IngestionService(db)
        document = ingestion_service.process_file_upload(
            file_obj,
            filename,
            request_id
        )

        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.utcnow()
        job.document_id = document.id
        db.commit()

        notify_job_status_http(job.id, job.request_id, JobStatus.COMPLETED, "Job completed successfully")

        task_duration_ms = int((time.time() - task_start_time) * 1000)
        logger.info(
            "File upload completed",
            job_id=job_id,
            request_id=request_id,
            document_id=document.id,
            latency_ms=task_duration_ms
        )

    except Exception as e:
        logger.error(
            "File upload failed",
            job_id=job_id,
            request_id=request_id,
            error=str(e),
            exc_info=True
        )

        job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
        if job:
            job.status = JobStatus.FAILED
            job.completed_at = datetime.utcnow()
            job.error_message = str(e)

            if job.document_id:
                from app.models.database import Document
                document = db.query(Document).filter(
                    Document.id == job.document_id
                ).first()
                if document:
                    document.status = DocumentStatus.FAILED
                    document.error_message = str(e)

            db.commit()
            notify_job_status_http(job.id, job.request_id, JobStatus.FAILED, str(e))

        if self.request.retries < self.max_retries:
            raise self.retry(exc=e, countdown=60 * (self.request.retries + 1))
        else:
            add_to_dlq(
                db=db,
                job_id=job_id,
                request_id=request_id,
                task_name="process_file_upload_from_path_task",
                task_args={
                    "job_id": job_id,
                    "request_id": request_id,
                    "filename": filename,
                    "pending_relative_path": pending_relative_path
                },
                error_message=str(e),
                retry_count=self.request.retries
            )
    finally:
        # Clean up pending file
        try:
            if full_path.exists():
                full_path.unlink()
            parent = full_path.parent
            if parent.exists() and not any(parent.iterdir()):
                parent.rmdir()
        except OSError:
            pass
        db.close()


@celery_app.task(bind=True, base=DatabaseTask, max_retries=3)
def process_url_ingestion_task(
    self,
    job_id: int,
    request_id: str,
    url: str
):
    """
    Process URL ingestion asynchronously.
    
    Args:
        job_id: Ingestion job ID
        request_id: Request ID
        url: URL to ingest
    """
    db = self.db
    task_start_time = time.time()
    try:
        # Get job
        job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
        if not job:
            logger.error("Job not found", job_id=job_id, request_id=request_id)
            return
        
        # Update job status
        job.status = JobStatus.PROCESSING
        job.started_at = datetime.utcnow()
        db.commit()
        
        logger.info(
            "Processing URL ingestion",
            job_id=job_id,
            request_id=request_id,
            document_id=job.document_id,
            url=url
        )
        
        # Notify clients about job starting
        notify_job_status_http(job.id, job.request_id, JobStatus.PROCESSING, "Job started processing")
        
        # Normalize URL (convert SEC XBRL viewer to plain text if needed)
        normalized_url, conversion_note = normalize_sec_url(url)
        if conversion_note:
            logger.info(
                "URL normalized",
                job_id=job_id,
                request_id=request_id,
                original_url=url,
                normalized_url=normalized_url,
                reason=conversion_note
            )

        # Fetch URL content with retries
        fetch_errors: list[str] = []
        content: bytes | None = None
        with httpx.Client(
            timeout=settings.HTTP_TIMEOUT,
            follow_redirects=True,
            max_redirects=settings.MAX_REDIRECTS,
            headers={"User-Agent": settings.HTTP_USER_AGENT}
        ) as client:
            for attempt in range(3):
                try:
                    response = client.get(normalized_url)
                    response.raise_for_status()
                    content = response.content
                    break
                except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as e:
                    err = str(e) or type(e).__name__
                    fetch_errors.append(f"attempt {attempt + 1}: {err}")
                    if attempt < 2:
                        time.sleep(2 * (attempt + 1))
                        continue
                    raise ValueError(
                        f"Failed to fetch URL after 3 attempts: {'; '.join(fetch_errors)}"
                    ) from e
                except httpx.HTTPStatusError as e:
                    err = str(e) or f"HTTP {e.response.status_code}"
                    if e.response.status_code >= 500 and attempt < 2:
                        fetch_errors.append(f"attempt {attempt + 1}: {err}")
                        time.sleep(2 * (attempt + 1))
                        continue
                    raise ValueError(f"Failed to fetch URL: {err}") from e

        if content is None:
            raise ValueError("Failed to fetch URL")

        content_size_mb = len(content) / (1024 * 1024)
        if content_size_mb > settings.MAX_FILE_SIZE_MB:
            raise ValueError(
                f"Content size ({content_size_mb:.2f}MB) exceeds maximum of {settings.MAX_FILE_SIZE_MB}MB"
            )
        
        # Process document
        logger.info(
            "Calling process_url_ingestion",
            job_id=job_id,
            request_id=request_id,
            url=url,
            content_size=len(content)
        )
        
        ingestion_service = IngestionService(db)
        document, is_idempotent = ingestion_service.process_url_ingestion(
            url,
            content,
            request_id
        )
        
        logger.info(
            "process_url_ingestion returned",
            job_id=job_id,
            request_id=request_id,
            document_id=document.id,
            returned_status=document.status,
            parser_used=getattr(document, 'parser_used', None),
            is_idempotent=is_idempotent
        )
        
        # Refresh document from database to get latest status
        db.refresh(document)
        
        logger.info(
            "Document refreshed from database",
            job_id=job_id,
            request_id=request_id,
            document_id=document.id,
            refreshed_status=document.status,
            parser_used=document.parser_used,
            error_message=document.error_message
        )
        
        # Verify document was processed successfully
        if document.status != DocumentStatus.COMPLETED:
            error_msg = f"Document processing failed: status={document.status}, error={document.error_message or 'No error message'}"
            logger.error(
                "URL ingestion failed - document not completed",
                job_id=job_id,
                request_id=request_id,
                document_id=document.id,
                document_status=document.status,
                error_message=document.error_message,
                parser_used=document.parser_used
            )
            raise ValueError(error_msg)
        
        # Update job status
        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.utcnow()
        job.document_id = document.id
        job.is_idempotent = is_idempotent
        db.commit()
        
        # Notify clients about job completion
        notify_job_status_http(job.id, job.request_id, JobStatus.COMPLETED, "Job completed successfully")
        
        task_duration_ms = int((time.time() - task_start_time) * 1000)
        logger.info(
            "URL ingestion completed",
            job_id=job_id,
            request_id=request_id,
            document_id=document.id,
            document_status=document.status,
            chunks_count=len(document.chunks) if hasattr(document, 'chunks') else 0,
            latency_ms=task_duration_ms
        )
        
    except Exception as e:
        logger.error(
            "URL ingestion failed",
            job_id=job_id,
            request_id=request_id,
            error=str(e),
            exc_info=True
        )
        
        # Update job and document status
        job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
        if job:
            job.status = JobStatus.FAILED
            job.completed_at = datetime.utcnow()
            job.error_message = str(e)
            
            if job.document_id:
                from app.models.database import Document
                document = db.query(Document).filter(
                    Document.id == job.document_id
                ).first()
                if document:
                    document.status = DocumentStatus.FAILED
                    document.error_message = str(e)
            
            db.commit()
            notify_job_status_http(job.id, job.request_id, JobStatus.FAILED, str(e))
        
        # Retry if not max retries
        if self.request.retries < self.max_retries:
            raise self.retry(exc=e, countdown=60 * (self.request.retries + 1))
        else:
            # Max retries reached, add to Dead Letter Queue
            add_to_dlq(
                db=db,
                job_id=job_id,
                request_id=request_id,
                task_name="process_url_ingestion_task",
                task_args={
                    "job_id": job_id,
                    "request_id": request_id,
                    "url": url
                },
                error_message=str(e),
                retry_count=self.request.retries
            )
    
    finally:
        db.close()
