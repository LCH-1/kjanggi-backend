import os
import tempfile

from celery import Celery
from celery.schedules import crontab

from datetime import datetime, timedelta
import re

from django.conf import settings
from django.core.management import call_command
from django.utils import timezone

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.conf.settings")

from core.base.logger import celery_logger as logger  # noqa: E402

app = Celery("core")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.timezone = getattr(settings, "TIME_ZONE", "UTC")
app.conf.enable_utc = True

app.conf.task_acks_late = True
app.conf.task_track_started = True

app.conf.broker_connection_retry_on_startup = True

app.conf.task_annotations = {"*": {"max_retries": 0}}

app.conf.beat_schedule = {
    "daily-model-backup-midnight": {
        "task": "core.backup_model_data",
        "schedule": crontab(minute=0, hour=0),
    },
}


@app.task(name="core.backup_model_data")
def backup_model_data():
    """모델 데이터를 주기적으로 백업"""
    backup_dir = os.path.join(str(settings.BASE_DIR), "backup")
    os.makedirs(backup_dir, exist_ok=True)

    date_str = timezone.localdate().strftime("%Y-%m-%d")
    backup_path = os.path.join(backup_dir, f"{date_str}.json")

    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            delete=False,
            dir=backup_dir,
            suffix=".json",
        ) as tmp:
            tmp_path = tmp.name
            call_command(
                "dumpdata",
                indent=2,
                natural_foreign=True,
                natural_primary=True,
                exclude=[
                    "admin.LogEntry",
                    "auth.Permission",
                    "contenttypes.ContentType",
                    "sessions.Session",
                ],
                stdout=tmp,
            )

        os.replace(tmp_path, backup_path)
        logger.info(f"모델 데이터 백업 완료: {backup_path}")

    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)

    cutoff_date = timezone.localdate() - timedelta(days=7)
    backup_filename_pattern = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")
    deleted_count = 0

    for filename in os.listdir(backup_dir):
        if not backup_filename_pattern.match(filename):
            continue

        file_date_str = filename.removesuffix(".json")
        file_date = datetime.strptime(file_date_str, "%Y-%m-%d").date()
        if file_date >= cutoff_date:
            continue

        file_path = os.path.join(backup_dir, filename)
        try:
            os.remove(file_path)
        except FileNotFoundError:
            continue
        except PermissionError:
            logger.warning(f"백업 파일 삭제 권한 없음: {file_path}")
            continue

        deleted_count += 1

    if deleted_count:
        logger.info(f"1주일 지난 백업 파일 삭제 완료: {deleted_count}개")


@app.task(name="rotate_general_logfile")
def rotate_general_logfile():
    """multi process 환경을 고려한 log rotation"""
    base_dir = settings.LOG_BASE_DIR
    log_filename = settings.LOG_FILENAME
    retention_days = int(settings.LOG_RETENTION_DAYS)

    os.makedirs(base_dir, exist_ok=True)
    active_path = os.path.join(base_dir, log_filename)

    today = timezone.localdate()
    short_date = today.strftime("%y%m%d")

    stem = os.path.splitext(log_filename)[0]
    rotated_filename = f"{stem}_{short_date}.log"
    rotated_path = os.path.join(base_dir, rotated_filename)

    if not os.path.exists(active_path):
        return

    if os.path.exists(rotated_path):
        return

    try:
        os.replace(active_path, rotated_path)
    except FileNotFoundError:
        return

    with open(active_path, "a", encoding="utf-8"):
        pass

    cutoff = today - timedelta(days=retention_days)
    for filename in os.listdir(base_dir):
        if not filename.endswith(".log"):
            continue
        if filename == log_filename:
            continue
        if not filename.startswith(f"{stem}_"):
            continue

        date_part = filename.replace(".log", "").rsplit("_", 1)[-1]
        if len(date_part) != 6 or not date_part.isdigit():
            continue

        try:
            file_date = timezone.datetime.strptime(date_part, "%y%m%d").date()
        except ValueError:
            continue

        if file_date <= cutoff:
            try:
                os.remove(os.path.join(base_dir, filename))
            except OSError:
                continue
