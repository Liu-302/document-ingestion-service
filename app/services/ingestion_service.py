"""Ingestion service for managing document ingestion."""
import io
from datetime import datetime
from typing import BinaryIO, Optional, Tuple
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import get_storage_backend
from app.models.database import (
    Document, IngestionJob, DocumentChunk, DocumentStatus, 
    JobStatus, SourceType
)
from app.models.schemas import DocumentResponse
from app.services.parser_service import ParserService
from app.services.chunking_service import ChunkingService
from app.utils.hashing import compute_file_hash, compute_hash
from app.utils.logging import get_logger
from app.utils.pii_redaction import redact_text

logger = get_logger(__name__)


class IngestionService:
    """Service for document ingestion operations."""
    
    def __init__(self, db: Session):
        """Initialize ingestion service."""
        self.db = db
        self.storage = get_storage_backend()
        self.parser_service = ParserService()
        self.chunking_service = ChunkingService()
    
    def check_idempotency(self, content_hash: str) -> Optional[Document]:
        """
        Check if document with same content hash already exists and is completed.
        
        Args:
            content_hash: Content hash to check
            
        Returns:
            Existing COMPLETED document if found, None otherwise.
            Only returns COMPLETED documents to ensure idempotency.
            PENDING or FAILED documents will be reprocessed.
        """
        return self.db.query(Document).filter(
            Document.content_hash == content_hash,
            Document.status == DocumentStatus.COMPLETED
        ).first()
    
    def create_document(
        self,
        content_hash: str,
        source_type: SourceType,
        original_filename: Optional[str] = None,
        original_url: Optional[str] = None
    ) -> Document:
        """
        Create a new document record.
        
        Args:
            content_hash: Content hash
            source_type: Source type
            original_filename: Original filename (for file uploads)
            original_url: Original URL (for URL ingestion)
            
        Returns:
            Created document
        """
        document = Document(
            content_hash=content_hash,
            source_type=source_type,
            original_filename=original_filename,
            original_url=original_url,
            status=DocumentStatus.PENDING,
        )
        self.db.add(document)
        self.db.flush()  # Flush to get ID
        return document
    
    def create_ingestion_job(
        self,
        document_id: Optional[int] = None,
        request_id: Optional[str] = None
    ) -> Tuple[IngestionJob, str]:
        """
        Create a new ingestion job.
        
        Args:
            document_id: Optional document ID
            request_id: Optional request ID (for streaming uploads, to match pending file path)
            
        Returns:
            Tuple of (job, request_id)
        """
        request_id = request_id or str(uuid4())
        job = IngestionJob(
            request_id=request_id,
            document_id=document_id,
            status=JobStatus.PENDING,
            created_at=datetime.utcnow(),
        )
        self.db.add(job)
        self.db.flush()
        return job, request_id
    
    def process_file_upload(
        self,
        file_obj: BinaryIO,
        filename: str,
        request_id: str,
        chunk_size: int = 8192
    ) -> Document:
        """
        Process file upload ingestion with streaming support.
        
        Args:
            file_obj: File object
            filename: Original filename
            request_id: Request ID
            chunk_size: Size of chunks to read at a time (default: 8KB)
            
        Returns:
            Processed document
        """
        # Compute content hash using streaming
        file_obj.seek(0)
        content_hash = compute_file_hash(file_obj, chunk_size=chunk_size)
        file_obj.seek(0)  # Reset file pointer after hash computation
        
        # Check idempotency (only for COMPLETED documents)
        existing_doc = self.check_idempotency(content_hash)
        if existing_doc:
            return existing_doc
        
        # Check if document exists but is PENDING or FAILED (need to reprocess)
        existing_pending_doc = self.db.query(Document).filter(
            Document.content_hash == content_hash
        ).first()
        
        if existing_pending_doc:
            # Reuse existing document but reprocess it
            document = existing_pending_doc
            # Reset status and clear error message if any
            document.status = DocumentStatus.PENDING
            document.error_message = None
            # Delete old chunks if any
            self.db.query(DocumentChunk).filter(
                DocumentChunk.document_id == document.id
            ).delete()
            self.db.flush()
        else:
            # Create new document
            document = self.create_document(
                content_hash=content_hash,
                source_type=SourceType.FILE_UPLOAD,
                original_filename=filename,
            )
        self.db.flush()  # Ensure document ID is available
        
        # Save file to storage using streaming
        storage_path = f"files/{document.id}/{filename}"
        file_obj.seek(0)  # Reset file pointer
        self.storage.save_file_streaming(storage_path, file_obj, chunk_size=chunk_size)
        
        # Parse document
        try:
            # Reset file pointer for parsing
            file_obj.seek(0)
            text, parser_name = self.parser_service.parse_file_streaming(
                file_obj, filename.split('.')[-1] if '.' in filename else '',
                chunk_size=chunk_size
            )
            
            # Apply PII redaction if enabled
            if settings.ENABLE_PII_REDACTION:
                text, redaction_stats = redact_text(
                    text,
                    replacement=settings.PII_REDACTION_REPLACEMENT
                )
                logger.info(
                    "PII redaction applied",
                    document_id=document.id,
                    total_redactions=redaction_stats["total_redactions"],
                    redactions_by_type=redaction_stats["redactions_by_type"]
                )
            
            # Save extracted text using streaming
            text_path = f"texts/{document.id}/extracted.txt"
            text_file = io.BytesIO(text.encode('utf-8'))
            self.storage.save_file(text_path, text_file)
            
            # Update document with parser info
            document.parser_used = parser_name
            document.status = DocumentStatus.COMPLETED
            
            # Create chunks
            chunks = self.chunking_service.chunk_text(text, document.id)
            for chunk_data in chunks:
                chunk = DocumentChunk(
                    document_id=document.id,
                    chunk_index=chunk_data['chunk_index'],
                    chunk_id=chunk_data['chunk_id'],
                    text_content=chunk_data['text_content'],
                )
                self.db.add(chunk)
            
            self.db.commit()
            return document
            
        except Exception as e:
            document.status = DocumentStatus.FAILED
            document.error_message = str(e)
            self.db.commit()
            raise
    
    def process_url_ingestion(
        self,
        url: str,
        content: bytes,
        request_id: str
    ) -> Tuple[Document, bool]:
        """
        Process URL ingestion.
        
        Args:
            url: Source URL
            content: Downloaded content
            request_id: Request ID
            
        Returns:
            Tuple of (processed document, is_idempotent)
        """
        # Compute content hash
        content_hash = compute_hash(content)
        logger.info(
            "Content hash computed",
            url=url,
            content_hash=content_hash[:16] + "...",
            content_size=len(content)
        )
        
        # Check idempotency (only for COMPLETED documents)
        existing_doc = self.check_idempotency(content_hash)
        if existing_doc:
            logger.info(
                "Found existing completed document",
                existing_document_id=existing_doc.id,
                url=url,
                content_hash=content_hash[:16] + "..."
            )
            return (existing_doc, True)
        
        # Determine file type from URL or content
        file_extension = self._get_file_extension_from_url(url)
        if not file_extension and content:
            # Try to detect from content
            if content.startswith(b'%PDF'):
                file_extension = 'pdf'
            elif b'<html' in content[:1000].lower():
                file_extension = 'html'
            else:
                file_extension = 'txt'
        
        # Check if document exists but is PENDING or FAILED (need to reprocess)
        existing_pending_doc = self.db.query(Document).filter(
            Document.content_hash == content_hash
        ).first()
        
        if existing_pending_doc:
            # Reuse existing document but reprocess it
            logger.info(
                "Found existing pending/failed document, will reprocess",
                document_id=existing_pending_doc.id,
                current_status=existing_pending_doc.status,
                url=url
            )
            document = existing_pending_doc
            # Reset status and clear error message if any
            document.status = DocumentStatus.PENDING
            document.error_message = None
            # Update URL if different
            if document.original_url != url:
                document.original_url = url
            # Delete old chunks if any
            old_chunks_count = self.db.query(DocumentChunk).filter(
                DocumentChunk.document_id == document.id
            ).count()
            if old_chunks_count > 0:
                logger.info(
                    "Deleting old chunks",
                    document_id=document.id,
                    old_chunks_count=old_chunks_count
                )
                self.db.query(DocumentChunk).filter(
                    DocumentChunk.document_id == document.id
                ).delete()
            self.db.flush()
        else:
            # Create new document
            logger.info(
                "Creating new document",
                url=url,
                content_hash=content_hash[:16] + "..."
            )
            document = self.create_document(
                content_hash=content_hash,
                source_type=SourceType.URL,
                original_url=url,
            )
        self.db.flush()  # Ensure document ID is available
        logger.info(
            "Document ready for processing",
            document_id=document.id,
            status=document.status,
            url=url
        )
        
        # Save content to storage
        storage_path = f"urls/{document.id}/{file_extension}"
        content_file = io.BytesIO(content)
        logger.info(
            "Saving content to storage",
            document_id=document.id,
            storage_path=storage_path
        )
        self.storage.save_file(storage_path, content_file)
        logger.info(
            "Content saved to storage",
            document_id=document.id,
            storage_path=storage_path
        )
        
        # Parse document
        try:
            logger.info(
                "Starting document parsing",
                document_id=document.id,
                url=url,
                file_extension=file_extension,
                current_status=document.status
            )
            
            # Reset file pointer for parsing
            content_file.seek(0)
            text, parser_name = self.parser_service.parse_file(
                content_file, file_extension
            )
            
            logger.info(
                "Document parsed successfully",
                document_id=document.id,
                parser_name=parser_name,
                text_length=len(text)
            )
            
            # Apply PII redaction if enabled
            if settings.ENABLE_PII_REDACTION:
                text, redaction_stats = redact_text(
                    text,
                    replacement=settings.PII_REDACTION_REPLACEMENT
                )
                logger.info(
                    "PII redaction applied",
                    document_id=document.id,
                    total_redactions=redaction_stats["total_redactions"],
                    redactions_by_type=redaction_stats["redactions_by_type"]
                )
            
            # Save extracted text
            text_path = f"texts/{document.id}/extracted.txt"
            text_file = io.BytesIO(text.encode('utf-8'))
            self.storage.save_file(text_path, text_file)
            
            logger.info(
                "Extracted text saved to storage",
                document_id=document.id,
                text_path=text_path
            )
            
            # Update document with parser info
            document.parser_used = parser_name
            document.status = DocumentStatus.COMPLETED
            
            logger.info(
                "Document status updated to COMPLETED",
                document_id=document.id,
                parser_used=parser_name
            )
            
            # Create chunks
            chunks = self.chunking_service.chunk_text(text, document.id)
            logger.info(
                "Text chunked",
                document_id=document.id,
                chunks_count=len(chunks)
            )
            
            for chunk_data in chunks:
                chunk = DocumentChunk(
                    document_id=document.id,
                    chunk_index=chunk_data['chunk_index'],
                    chunk_id=chunk_data['chunk_id'],
                    text_content=chunk_data['text_content'],
                )
                self.db.add(chunk)
            
            logger.info(
                "Chunks added to session",
                document_id=document.id,
                chunks_count=len(chunks)
            )
            
            # Commit transaction
            self.db.commit()
            logger.info(
                "Database transaction committed",
                document_id=document.id,
                status=document.status
            )
            
            # Refresh document to ensure we have latest state
            self.db.refresh(document)
            logger.info(
                "Document refreshed from database",
                document_id=document.id,
                final_status=document.status,
                parser_used=document.parser_used,
                chunks_count=len(document.chunks)
            )
            
            return (document, False)
            
        except Exception as e:
            document.status = DocumentStatus.FAILED
            document.error_message = str(e)
            self.db.commit()
            raise
    
    def _get_file_extension_from_url(self, url: str) -> str:
        """Extract file extension from URL."""
        from urllib.parse import urlparse
        parsed = urlparse(url)
        path = parsed.path
        
        if '.' in path:
            return path.split('.')[-1].lower()
        
        return 'html'  # Default to HTML for URLs
