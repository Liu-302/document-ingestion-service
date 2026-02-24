"""Main FastAPI application."""
import time
from fastapi import FastAPI, Request, WebSocket, Depends
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.api.routes import ingestion, documents, dlq, internal
from app.core.config import settings
from app.core.security import limiter
from app.utils.logging import configure_logging, get_logger

# Configure logging
configure_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)

# Create FastAPI app
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Production-ready document ingestion service",
    version="1.0.0",
)

# Configure OpenAPI security for Swagger UI
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi
    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    if "components" not in openapi_schema:
        openapi_schema["components"] = {}
    if "securitySchemes" not in openapi_schema["components"]:
        openapi_schema["components"]["securitySchemes"] = {}
    
    openapi_schema["components"]["securitySchemes"]["ApiKeyAuth"] = {
        "type": "apiKey",
        "in": "header",
        "name": "X-API-Key",
        "description": "Enter your API key (default: dev-api-key-123)"
    }
    openapi_schema["security"] = [{"ApiKeyAuth": []}]
    app.openapi_schema = openapi_schema
    return app.openapi_schema

app.openapi = custom_openapi

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# Add rate limit exception handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# Add middleware to track request latency
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Middleware to track request processing time and add latency_ms to request state."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    latency_ms = int(process_time * 1000)
    request.state.latency_ms = latency_ms
    return response


# Include routers
app.include_router(
    ingestion.router,
    prefix=f"{settings.API_V1_STR}/ingestion",
    tags=["ingestion"]
)

# Include WebSocket router separately
from app.api.routes.websocket import router as websocket_router
app.include_router(websocket_router, prefix="/ws", tags=["websocket"])

app.include_router(
    documents.router,
    prefix=f"{settings.API_V1_STR}/documents",
    tags=["documents"]
)

app.include_router(
    dlq.router,
    prefix=f"{settings.API_V1_STR}/dlq",
    tags=["dead-letter-queue"]
)

app.include_router(
    internal.router,
    prefix="/internal",
    tags=["internal"]
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Ingestion Service API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}

# Simple WebSocket test endpoint
@app.websocket("/test-ws")
async def websocket_test(websocket: WebSocket):
    """Simple WebSocket test endpoint."""
    await websocket.accept()
    await websocket.send_text("WebSocket connected successfully!")
    while True:
        data = await websocket.receive_text()
        await websocket.send_text(f"Received: {data}")

# Import WebSocket dependencies
from app.core.websocket_manager import websocket_manager
from app.core.database import get_db
from app.models.database import IngestionJob

# Main WebSocket endpoint
@app.websocket("/ws/jobs/{request_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    request_id: str,
    db = Depends(get_db)
):
    """WebSocket endpoint for real-time job status updates."""
    logger.info(f"WebSocket connection attempt for request_id: {request_id}")
    
    # Check if request_id exists in database
    job = db.query(IngestionJob).filter(IngestionJob.request_id == request_id).first()
    if not job:
        await websocket.accept()
        logger.warning(f"Request ID not found: {request_id}")
        await websocket.close(code=4001, reason="Request ID not found")
        return
    
    logger.info(f"Request ID found, connecting: {request_id}")
    await websocket_manager.connect(websocket, request_id)
    
    try:
        while True:
            # Keep the connection alive
            data = await websocket.receive_text()
            logger.info(f"Received message: {data}")
            
            # Optionally, send current job status on connection
            job = db.query(IngestionJob).filter(IngestionJob.request_id == request_id).first()
            if job:
                await websocket_manager.broadcast_job_status(job, request_id)
    
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await websocket_manager.disconnect(websocket, request_id)
