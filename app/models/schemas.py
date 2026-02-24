"""Pydantic schemas for API requests and responses."""
from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class SourceType(str, Enum):
    """Document source type enumeration."""
    FILE_UPLOAD = "file_upload"
    URL = "url"


class JobStatus(str, Enum):
    """Job status enumeration."""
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


# Request Schemas
class URLIngestionRequest(BaseModel):
    """Request schema for URL ingestion."""
    url: str = Field(..., description="URL to ingest")


class DocumentListQuery(BaseModel):
    """Query parameters for document listing."""
    source_type: Optional[SourceType] = None
    status: Optional[DocumentStatus] = None
    limit: int = Field(default=10, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


# Response Schemas
class DocumentChunkResponse(BaseModel):
    """Response schema for document chunk."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    chunk_id: str
    chunk_index: int
    text_content: str


class DocumentResponse(BaseModel):
    """Response schema for document."""
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)
    
    id: int
    content_hash: str
    source_type: SourceType
    original_filename: Optional[str] = None
    original_url: Optional[str] = None
    ingest_time: datetime
    parser_used: Optional[str] = None
    status: DocumentStatus
    error_message: Optional[str] = None
    chunks: Optional[List[DocumentChunkResponse]] = None


# Job Status Update Schema
class JobStatusUpdate(BaseModel):
    """Response schema for job status updates."""
    model_config = ConfigDict(from_attributes=True)
    
    job_id: int
    request_id: str
    status: JobStatus
    message: str
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error_message: Optional[str] = None


class IngestionJobResponse(BaseModel):
    """Response schema for ingestion job."""
    model_config = ConfigDict(from_attributes=True, use_enum_values=True)
    
    id: int
    request_id: str
    document_id: Optional[int] = None
    status: JobStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    message: str  # Always has a value
    document: Optional[DocumentResponse] = None


class IngestionJobCreateResponse(BaseModel):
    """Response schema for job creation."""
    model_config = ConfigDict(use_enum_values=True)
    
    job_id: int
    request_id: str
    status: JobStatus
    message: str


class DocumentListResponse(BaseModel):
    """Response schema for document list."""
    total: int
    limit: int
    offset: int
    documents: List[DocumentResponse]


class ErrorResponse(BaseModel):
    """Error response schema."""
    error: str
    detail: Optional[str] = None
    request_id: Optional[str] = None


class DeadLetterQueueResponse(BaseModel):
    """Response schema for Dead Letter Queue entry."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    job_id: int
    request_id: str
    task_name: str
    task_args: Optional[str] = None
    error_message: str
    error_traceback: Optional[str] = None
    retry_count: int
    created_at: datetime
    resolved_at: Optional[datetime] = None
    resolved: bool


class DeadLetterQueueListResponse(BaseModel):
    """Response schema for Dead Letter Queue list."""
    total: int
    limit: int
    offset: int
    entries: List[DeadLetterQueueResponse]
