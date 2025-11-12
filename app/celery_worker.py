import os
from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "worker",
    broker=REDIS_URL,
    backend=os.getenv("CELERY_RESULT_BACKEND", REDIS_URL),
)

# recommended configuration for production readiness
celery_app.conf.update(
    task_track_started=True,
    worker_disable_rate_limits=True,
    accept_content=["json"],
    task_serializer='json',
    result_serializer='json',
)

# Import tasks so Celery can discover and register them
celery_app.autodiscover_tasks(['app.tasks'])
