"""Hintergrundverarbeitung (Celery mit Redis als Broker).

Phase 1: LDAP-Nachprüfung aktiver Sitzungen sowie Bereinigung abgelaufener Sitzungen und
Anmeldeversuche. Phase 2: E-Mail-Versand (Outbox), Virenprüfung, Bereinigung nicht abgesendeter
Uploads, zeitgesteuerte Stellenveröffentlichung. Phase 3: Wiedervorlagen und Eskalationen (stündlich).
0.3.1: Update-Mitteilung an alle Mitarbeitenden, einmal je Version.
0.5.0: tägliche Löschroutine (Fristen, Pool-Einwilligungen, Löschsperren).
0.5.2: E-Mail-Eingang (Abruf des Bewerbungspostfachs alle zwei Minuten, tägliche Bereinigung).
"""

from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_ready

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

celery_app = Celery("recruiting", broker=settings.redis_dsn, include=["app.workers.tasks"])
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
        # NF-04: erster Versandversuch binnen 60 Sekunden, auch wenn der Sofortanstoß verloren geht
        "mail-dispatch": {"task": "recruiting.mail_dispatch", "schedule": 15.0},
        "document-scan": {"task": "recruiting.document_scan", "schedule": 30.0},
        "documents-cleanup": {"task": "recruiting.documents_cleanup", "schedule": 3600.0},
        "job-postings-schedule": {"task": "recruiting.job_postings_schedule", "schedule": 300.0},
        "workflow-hourly": {"task": "recruiting.workflow_hourly", "schedule": 3600.0},
        # Update-Mitteilung bei neuer Version (einmal je Version; wartet, bis SMTP aktiv ist)
        "release-notify": {"task": "recruiting.release_notify", "schedule": 300.0},
        # DS-01: tägliche Löschroutine (Europe/Berlin); verpasste Läufe holt der nächste Lauf nach
        "retention-daily": {"task": "recruiting.retention_daily", "schedule": crontab(hour=2, minute=17)},
        # E-Mail-Eingang: ohne aktive Konfiguration endet der Lauf sofort
        "mail-intake-fetch": {"task": "recruiting.mail_intake_fetch", "schedule": 120.0},
        "mail-intake-purge": {"task": "recruiting.mail_intake_purge", "schedule": crontab(hour=2, minute=47)},
    },
)


@worker_ready.connect
def _announce_release(**_: object) -> None:
    """Nach dem Start (z. B. nach einem Update) die Update-Mitteilung sofort prüfen statt erst nach 5 Minuten."""
    celery_app.send_task("recruiting.release_notify")
