"""Hintergrundverarbeitung (Celery mit Redis als Broker).

Phase 1: LDAP-Nachprüfung aktiver Sitzungen sowie Bereinigung abgelaufener Sitzungen und
Anmeldeversuche. Weitere Jobs (E-Mail, Fristen, Löschung) folgen in späteren Phasen.
"""

from celery import Celery

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

celery_app = Celery("recruiting", broker=settings.redis_url, include=["app.workers.tasks"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_backend=None,
    task_ignore_result=True,
    timezone="Europe/Berlin",
    enable_utc=True,
    worker_hijack_root_logger=False,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "ldap-revalidate": {"task": "recruiting.ldap_revalidate", "schedule": 60.0},
        "sessions-cleanup": {"task": "recruiting.sessions_cleanup", "schedule": 15 * 60.0},
        "login-attempts-cleanup": {"task": "recruiting.login_attempts_cleanup", "schedule": 6 * 3600.0},
    },
)
