"""SQLAlchemy database models."""
from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey, Index, 
    Boolean, Enum as SQLEnum
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class SourceType(str, Enum):
    """Document source type enumeration."""
    FILE_UPLOAD = "file_upload"
    URL = "url"


class JobStatus(str, Enum):
    """Ingestion job status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentStatus(str, Enum):
    """Document status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class Document(Base):
    """Document model."""
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    content_hash = Column(String(64), unique=True, index=True, nullable=False)
    source_type = Column(SQLEnum(SourceType), nullable=False)
    original_filename = Column(String(500), nullable=True)
    original_url = Column(String(1000), nullable=True)
    ingest_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    parser_used = Column(String(100), nullable=True)
    status = Column(SQLEnum(DocumentStatus), default=DocumentStatus.PENDING, nullable=False)
    error_message = Column(Text, nullable=True)
    
    # Relationships
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    jobs = relationship("IngestionJob", back_populates="document")
    
    # Indexes
    __table_args__ = (
        Index('idx_documents_content_hash', 'content_hash'),
        Index('idx_documents_source_type', 'source_type'),
        Index('idx_documents_status', 'status'),
        Index('idx_documents_ingest_time', 'ingest_time'),
    )


class IngestionJob(Base):
    """Ingestion job model."""
    __tablename__ = "ingestion_jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(100), unique=True, index=True, nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    status = Column(SQLEnum(JobStatus), default=JobStatus.PENDING, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    is_idempotent = Column(Boolean, default=False, nullable=False)
    
    # Relationships
    document = relationship("Document", back_populates="jobs")
    
    # Indexes
    __table_args__ = (
        Index('idx_ingestion_jobs_request_id', 'request_id'),
        Index('idx_ingestion_jobs_status', 'status'),
        Index('idx_ingestion_jobs_created_at', 'created_at'),
    )


class DocumentChunk(Base):
    """Document chunk model."""
    __tablename__ = "document_chunks"
    
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    chunk_id = Column(String(100), unique=True, index=True, nullable=False)
    text_content = Column(Text, nullable=False)
    
    # Relationships
    document = relationship("Document", back_populates="chunks")
    
    # Indexes
    __table_args__ = (
        Index('idx_document_chunks_document_id', 'document_id'),
        Index('idx_document_chunks_chunk_id', 'chunk_id'),
        Index('idx_document_chunks_doc_chunk', 'document_id', 'chunk_index'),
    )


class DeadLetterQueue(Base):
    """Dead Letter Queue model for failed tasks after max retries."""
    __tablename__ = "dead_letter_queue"
    
    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("ingestion_jobs.id"), nullable=False, index=True)
    request_id = Column(String(100), nullable=False, index=True)
    task_name = Column(String(200), nullable=False)  # e.g., "process_file_upload_task"
    task_args = Column(Text, nullable=True)  # JSON string of task arguments
    error_message = Column(Text, nullable=False)
    error_traceback = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)
    resolved = Column(Boolean, default=False, nullable=False)
    
    # Relationships
    job = relationship("IngestionJob")
    
    # Indexes
    __table_args__ = (
        Index('idx_dlq_job_id', 'job_id'),
        Index('idx_dlq_request_id', 'request_id'),
        Index('idx_dlq_resolved', 'resolved'),
        Index('idx_dlq_created_at', 'created_at'),
    )
