# Ingestion Service

A production-ready document ingestion service that accepts file uploads and URLs, extracts text and metadata, and stores results in PostgreSQL and object storage. Built with FastAPI, Celery, PostgreSQL, Redis, and MinIO.

---

## Quick Start

### Prerequisites

- Docker Desktop (with Docker Compose)

### Start the Service

**Windows:**
```bash
cd your\path\ingestion-service
docker-compose up -d
```

**Mac/Linux:**
```bash
cd ~/ingestion-service
docker-compose up -d
```

Wait 30 seconds, then verify:

**Windows (PowerShell):**
```powershell
Invoke-RestMethod -Uri http://localhost:8000/health
```

**Mac/Linux:**
```bash
curl http://localhost:8000/health
```

Expected output: `{"status":"healthy"}`

---

## API Examples

### Base URL
```
http://localhost:8000
```

### 1. Upload File

**Mac/Linux:**
```bash
curl -X POST http://localhost:8000/api/v1/ingestion/upload -F "file=@/path/to/document.pdf"
```

**Windows (PowerShell):**
```powershell
$filePath = "C:\path\to\document.pdf"; $form = @{file = Get-Item -Path $filePath}; Invoke-RestMethod -Uri http://localhost:8000/api/v1/ingestion/upload -Method Post -Form $form
```

**Response:**
```json
{
  "job_id": 1,
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending",
  "message": "File upload job created"
}
```

*Note: Use the `job_id` from this response to check job status (see example 3).*

### 2. Ingest URL

**Mac/Linux:**
```bash
curl.exe -X POST http://localhost:8000/api/v1/ingestion/url -H "Content-Type: application/json" -d '{"url": "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm"}'
```

**Windows (PowerShell):**
```powershell
$body = '{"url": "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm"}'; Invoke-RestMethod -Uri http://localhost:8000/api/v1/ingestion/url -Method Post -Body $body -ContentType "application/json"
```

### 3. Check Job Status

*Note: Replace `1` with the actual `job_id` from the upload/URL ingestion response.*

**Mac/Linux:**
```bash
curl http://localhost:8000/api/v1/ingestion/1
```

**Windows (PowerShell):**
```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/ingestion/1
```

### 4. WebSocket Real-time Notifications

*Note: Replace the `requestId` below with the actual `request_id` from the upload/URL ingestion response.*

**JavaScript Example:**
```javascript
const requestId = "your-request-id-here"; // Use the actual request_id from your ingestion response
const socket = new WebSocket(`ws://localhost:8000/ws/jobs/${requestId}`);

socket.onopen = function() {
    console.log('WebSocket connected');
};

socket.onmessage = function(event) {
    const data = JSON.parse(event.data);
    console.log('Status update:', data.status, data.message);
    // Update your UI with the status
};

socket.onclose = function() {
    console.log('WebSocket disconnected');
};
```

### 5. List Documents

**Mac/Linux:**
```bash
curl http://localhost:8000/api/v1/documents/
```

**Windows (PowerShell):**
```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/documents/
```

### 6. Get Document Chunks

*Note: Replace `1` with the actual `document_id` from the document list or job status response.*

**Mac/Linux:**
```bash
curl http://localhost:8000/api/v1/documents/1/chunks
```

**Windows (PowerShell):**
```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/documents/1/chunks
```

---

## Testing

### Run All Tests
```bash
docker exec ingestion_api pytest -v
```

### Run Specific Test Suite
```bash
# Unit tests only
docker exec ingestion_api pytest tests/unit/ -v

# Integration tests only
docker exec ingestion_api pytest tests/integration/ -v
```

### Test with Your Own Files

**Mac/Linux:**
```bash
# Upload a PDF file
curl -X POST http://localhost:8000/api/v1/ingestion/upload -F "file=@/path/to/your/document.pdf"

# Ingest from URL
curl -X POST http://localhost:8000/api/v1/ingestion/url -H "Content-Type: application/json" -d '{"url": "https://example.com/document.pdf"}'
```

**Windows (PowerShell):**
```powershell
# Upload a PDF file
$filePath = "C:\path\to\your\document.pdf"; $form = @{file = Get-Item -Path $filePath}; Invoke-RestMethod -Uri http://localhost:8000/api/v1/ingestion/upload -Method Post -Form $form

# Ingest from URL
$body = '{"url": "https://example.com/document.pdf"}'; Invoke-RestMethod -Uri http://localhost:8000/api/v1/ingestion/url -Method Post -Body $body -ContentType "application/json"
```

---

## Additional Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) - System architecture and data flow
- API Documentation (Swagger UI): http://localhost:8000/docs
