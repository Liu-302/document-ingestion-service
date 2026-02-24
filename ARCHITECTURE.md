# System Architecture

## Overview

The Ingestion Service is a production-ready document ingestion platform that processes file uploads and URLs, extracts text and metadata, and stores results with real-time notifications.

## Architecture Diagram

```
Client App (Browser/CLI)
      |
      | HTTP REST API
      v
API Gateway (FastAPI)
      |
      | WebSocket
      v
WebSocket Manager
      |
      | Real-time Notifications
      v
Task Queue (Redis/Celery)
      |
      | Task Messages
      v
Worker (Async Tasks)
      |
      | Database Operations
      v
Database (PostgreSQL)
      |
      | File Storage
      v
Object Store (MinIO/S3)
      |
      | Document Parsing
      v
Parser (PDF/TXT/HTML)
      |
      | Text Extraction
      v
Storage Service
      |
      | Metadata DB
      v
Metadata Database (Document Metadata)
```

## Core Components

### 1. API Layer (FastAPI)
- **REST API**: Handles file uploads and URL ingestion
- **WebSocket Endpoint**: Provides real-time status notifications
- **Authentication**: API key validation and rate limiting
- **Request Validation**: Input validation and security checks

### 2. Task Processing (Celery + Redis)
- **Asynchronous Processing**: Offloads heavy processing from the API
- **Task Queue**: Redis-backed message queue for task distribution
- **Worker Pool**: Multiple workers process ingestion tasks concurrently
- **Retries**: Built-in retry mechanism for failed tasks

### 3. Streaming File Processing
- **Chunked File Handling**: Processes files in small chunks to reduce memory usage
- **Stream-based Operations**: File hashing, parsing, and storage using streams
- **Memory Efficiency**: Avoids loading entire files into memory
- **Large File Support**: Can handle files of any size without memory limits

### 4. Real-time Notifications (WebSocket)
- **Connection Management**: Tracks active WebSocket connections
- **Status Broadcasting**: Sends real-time status updates to connected clients
- **Event-driven**: Notifies clients of job status changes immediately
- **Eliminates Polling**: Clients receive updates without frequent HTTP requests

### 5. Document Processing
- **File Parsing**: Extracts text from PDF, TXT, and HTML files
- **Content Hashing**: SHA256 hash for content-based idempotency
- **Text Chunking**: Splits documents into manageable chunks
- **Metadata Extraction**: Captures document metadata and processing info

### 6. Storage
- **Database**: PostgreSQL for metadata and job tracking
- **Object Storage**: MinIO for file storage (S3-compatible)
- **File System**: Local storage with clean interface
- **Data Abstraction**: Storage-agnostic design for flexibility

## Data Flow

### File Upload Flow
1. **Client** → Uploads file via HTTP POST to API
2. **API** → Validates file, creates job record in DB, returns job_id
3. **API** → Sends task to Celery queue
4. **Worker** → Processes file (streaming), extracts text, stores results
5. **Worker** → Updates job status in DB
6. **WebSocket Manager** → Notifies connected clients of status updates

### URL Ingestion Flow
1. **Client** → Sends URL via HTTP POST to API
2. **API** → Fetches URL content, creates job record, returns job_id
3. **API** → Sends task to Celery queue
4. **Worker** → Downloads content, processes, stores results
5. **Worker** → Updates job status in DB
6. **WebSocket Manager** → Notifies connected clients of status updates

## Key Features

### Memory Efficiency
- Stream-based file processing avoids full memory loading
- Configurable chunk size for balanced performance and memory usage
- Supports arbitrarily large files without memory constraints

### Real-time Updates
- WebSocket connections provide instant status notifications
- Eliminates the need for client-side polling
- Reduces network overhead and server load

### Scalability
- Asynchronous processing handles high concurrency
- Worker pool can scale horizontally
- Storage-agnostic design for different deployment environments

### Reliability
- Task queue with retry mechanism
- Content-based idempotency prevents duplicate work
- Structured logging for observability

## Technology Stack

- **Web Framework**: FastAPI (Python 3.8+)
- **Task Queue**: Celery with Redis
- **Database**: PostgreSQL
- **Object Storage**: MinIO (S3-compatible)
- **WebSocket**: Starlette WebSocket support
- **File Parsing**: pdfplumber, beautifulsoup4, python-magic
- **Logging**: structlog with JSON output

## Deployment

### Development
```bash
docker-compose up -d
```

### Production
- Scale workers based on load
- Configure proper resource limits
- Set up monitoring and alerting
- Implement proper backup strategies

## API Endpoints

### REST API
- `POST /api/v1/ingestion/upload` - File upload
- `POST /api/v1/ingestion/url` - URL ingestion  
- `GET /api/v1/ingestion/{job_id}` - Check job status
- `GET /api/v1/documents/` - List documents
- `GET /api/v1/documents/{document_id}/chunks` - Get document chunks

### WebSocket
- `ws://localhost:8000/ws/jobs/{request_id}` - Real-time job status updates (connect using the request_id returned by the ingestion APIs)

## Configuration

Key configuration options:
- `MAX_FILE_SIZE_MB` - Maximum file size for uploads
- `CHUNK_SIZE` - File processing chunk size (bytes)
- `RATE_LIMIT_PER_MINUTE` - API rate limiting
- `API_KEY` - Authentication key
- `ENABLE_PII_REDACTION` - PII redaction toggle

## Monitoring and Observability

- Structured JSON logging with request_id, job_id, and status
- Health check endpoints
- WebSocket connection metrics
- Task processing statistics
- Error tracking and alerts

## Security

- API key authentication
- Rate limiting
- Input validation
- Safe URL fetching (no localhost/private IP access)
- Content-based idempotency to prevent duplicate processing