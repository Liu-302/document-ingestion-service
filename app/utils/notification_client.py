"""Sync HTTP client for worker to trigger WebSocket notifications via API."""
import httpx
from app.core.config import settings
from app.models.database import JobStatus


def notify_job_status_http(job_id: int, request_id: str, status: JobStatus, message: str = ""):
    """
    Call API internal endpoint to broadcast job status to WebSocket clients.
    Used by Celery worker (sync context).
    """
    url = f"{settings.API_INTERNAL_URL.rstrip('/')}/internal/notify-job-status"
    payload = {
        "job_id": job_id,
        "request_id": request_id,
        "status": status.value if hasattr(status, "value") else str(status),
        "message": message,
    }
    headers = {"X-Internal-Key": settings.INTERNAL_API_KEY, "Content-Type": "application/json"}
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(url, json=payload, headers=headers)
            if resp.status_code != 200:
                # Log but don't fail the task
                import logging
                logging.getLogger(__name__).warning(
                    f"Notification failed: {resp.status_code} {resp.text}"
                )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Notification request failed: {e}")
