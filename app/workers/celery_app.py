"""Celery application configuration."""
from celery import Celery

from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "ingestion_worker",
    broker=settings.CELERY_BROKER,
    backend=settings.CELERY_BACKEND,
    include=['app.workers.tasks']
)

# Celery configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes
    task_soft_time_limit=240,  # 4 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=50,
    result_expires=3600,  # 1 hour
)
