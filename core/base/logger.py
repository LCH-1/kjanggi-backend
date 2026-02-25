import os
import json
import gzip
import shutil
import glob
import re

import logging
import logging.handlers

import asgiref
import django
import rest_framework

from datetime import datetime, timedelta

from django.conf import settings
from django.core.management.color import color_style
from rich import get_console
from rich.console import Console
from rich.highlighter import NullHighlighter
from rich.logging import RichHandler
from rich.pretty import pretty_repr

from core.lib.utils import get_client_ip

DEFAULT_SETTING = {
    "level": logging.NOTSET,
    "show_time": False,
    "show_level": False,
    "show_path": False,
    "rich_tracebacks": True,
    "tracebacks_extra_lines": 5,
    "tracebacks_suppress": [django, rest_framework, asgiref],
}

DEFAULT_LOG_FILENAME = settings.LOG_FILENAME


class BaseRichHandler(RichHandler):
    """Base class for Rich Handlers with default settings."""

    def __init__(self, *args, **kwargs):
        kwargs.update(DEFAULT_SETTING)
        super().__init__(*args, **kwargs)


class DefaultLogHandler(BaseRichHandler):
    """기본적으로 사용되는 핸들러"""


class ConsoleLogHandler(BaseRichHandler):
    """콘솔에 로그를 출력하는 핸들러"""

    def __init__(self, *args, **kwargs):
        kwargs["highlighter"] = NullHighlighter()
        super().__init__(*args, **kwargs)


class NoOutputLogHandler(BaseRichHandler):
    """로그를 출력하지 않는 핸들러"""

    def __init__(self, *args, **kwargs):
        kwargs["console"] = Console(quiet=True)
        super().__init__(*args, **kwargs)


class LogFileHandler(BaseRichHandler):
    """파일에 로그를 출력하는 핸들러"""

    def __init__(self, *args, **kwargs):
        os.makedirs(settings.LOG_BASE_DIR, exist_ok=True)
        # pylint: disable-next=consider-using-with
        self._log_file = open(settings.LOGFILE, "a", encoding="utf-8")
        kwargs["console"] = Console(file=self._log_file, width=150)
        super().__init__(*args, **kwargs)

    def close(self):
        try:
            if hasattr(self, "_log_file") and self._log_file and not self._log_file.closed:
                self._log_file.close()
        except (OSError, ValueError):
            pass
        super().close()


class TimedRotatingFileHandler(logging.handlers.TimedRotatingFileHandler):
    """로그 파일을 날짜별로 생성하는 핸들러"""

    def __init__(self, *args, **kwargs):
        os.makedirs(settings.LOG_BASE_DIR, exist_ok=True)
        self.base_log_dir = settings.LOG_BASE_DIR

        log_filename = os.path.join(self.base_log_dir, DEFAULT_LOG_FILENAME)

        kwargs.update({
            "filename": log_filename,
            "when": "midnight",
            "interval": 1,
            "backupCount": settings.LOG_RETENTION_DAYS,
            "encoding": "utf-8",
        })
        super().__init__(*args, **kwargs)

        self.namer = self._custom_namer

    def _custom_namer(self, default_name):
        """백업 파일명을 DEFAULT_LOG_FILENAME_YYMMDD.log 형태로 변경"""
        if "." in default_name and not default_name.endswith(".log"):
            date_part = default_name.split(".")[-1]

            try:
                date_obj = datetime.strptime(date_part, "%Y-%m-%d")
                short_date = date_obj.strftime("%y%m%d")

                base_name = default_name.split(".log.")[0]
                new_name = f"{base_name}_{short_date}.log"

                return new_name

            except ValueError:
                pass

        return default_name

    def doRollover(self):
        """TimedRotatingFileHandler의 기본 rollover 후 커스텀 처리"""
        super().doRollover()

        self._process_log_files()

    def _extract_date_from_filename(self, filename):
        """파일명에서 날짜를 추출하는 공통 함수"""
        if filename == DEFAULT_LOG_FILENAME:
            return None

        if filename.endswith(".log") and "_" in filename:
            date_part = filename.replace(".log", "").rsplit("_", 1)[-1]
            if len(date_part) == 6 and date_part.isdigit():
                try:
                    return datetime.strptime(date_part, "%y%m%d").date()
                except ValueError:
                    pass

        return None

    def _process_log_files(self):
        """로그 파일 처리 (압축, 백업, 정리)"""
        now = datetime.now().date()
        cleanup_date = now - timedelta(days=settings.LOG_RETENTION_DAYS)

        log_files = glob.glob(os.path.join(self.base_log_dir, "*.log"))

        for log_file in log_files:
            try:
                filename = os.path.basename(log_file)
                file_date = self._extract_date_from_filename(filename)

                if file_date is None:
                    continue

                # 보관 기간이 지난 경우 삭제
                if file_date <= cleanup_date:
                    self._remove_file(log_file)

            # pylint: disable-next=broad-exception-caught
            except Exception as e:
                logger.error(f"로그 파일 처리 중 오류 발생: {filename} - {e}")
                continue

    def _remove_file(self, log_file):
        try:
            os.remove(log_file)
        except OSError:
            pass


class WatchedFileHandler(logging.handlers.WatchedFileHandler):
    """
    멀티프로세스 환경에서 파일 롤오버를 외부(또는 별도 프로세스)에서 수행하고,
    워커 프로세스는 파일 변경(inode 변경)을 감지해 재오픈하도록 하는 핸들러.
    """

    def __init__(self, *args, **kwargs):
        os.makedirs(settings.LOG_BASE_DIR, exist_ok=True)
        log_filename = os.path.join(settings.LOG_BASE_DIR, DEFAULT_LOG_FILENAME)
        kwargs.update({
            "filename": log_filename,
            "encoding": "utf-8",
            "delay": True,
        })
        super().__init__(*args, **kwargs)


class DefaultLogger(logging.Logger):
    """로그 출력 시 pretty format 적용"""

    def __init__(self, name, level=logging.NOTSET):
        super().__init__(name, level)
        self.manager = logging.Logger.manager
        logging.Logger.manager.loggerDict[name] = self

    def debug(self, msg="", *args, **kwargs):
        super().debug(msg, *args, **kwargs)

    def info(self, msg="", *args, **kwargs):
        super().info(msg, *args, **kwargs)

    def warning(self, msg="", *args, **kwargs):
        super().warning(msg, *args, **kwargs)

    def error(self, msg="", *args, **kwargs):
        super().error(msg, *args, **kwargs)

    def critical(self, msg="", *args, **kwargs):
        super().critical(msg, *args, **kwargs)

    def exception(self, msg, *args, exc_info=True, **kwargs):
        self.error("Exception occurred in try/except!")
        self.error(msg, exc_info=exc_info, stack_info=True)
        self.error("End of exception info, code is still running")

    def findCaller(self, stack_info=False, stacklevel=1):
        # 정확한 filename 추적을 위해 stacklevel 수정
        return super().findCaller(stack_info, stacklevel=3)


class DefaultFormatter(logging.Formatter):
    """logging에 user 정보를 추가하는 formatter"""

    def set_record(self, record):
        if not (request := getattr(record, "request", None)):
            from core.lib.middleware import local
            request = getattr(local, "django_request", None)

        record.userinfo = f"[{get_client_ip(request)}] {getattr(request, 'user', '-')}" if request else "-"

        try:
            record.filepath = "/".join(record.pathname.replace("\\", "/").rsplit("/", 2)[1:])

        except:
            record.filepath = record.filename

        if settings.IS_LOCAL:
            record.levelname_summary = record.levelname[0]

    def format(self, record):
        self.set_record(record)
        return super().format(record)


class ConsoleFormatter(DefaultFormatter):
    """console에 출력하는 log의 color style 설정"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style = self.configure_style(color_style())

    def configure_style(self, style):
        style.DEBUG = style.HTTP_NOT_MODIFIED
        style.INFO = style.HTTP_INFO
        style.WARNING = style.HTTP_NOT_FOUND
        style.ERROR = style.ERROR
        style.CRITICAL = style.HTTP_SERVER_ERROR
        return style

    def colorizer(self, record):
        message = logging.Formatter.format(self, record)
        colorizer = getattr(self.style, record.levelname, self.style.HTTP_SUCCESS)
        return colorizer(message)

    def format(self, record):
        self.set_record(record)
        if record.exc_info or record.exc_text or record.stack_info:
            return super().format(record)
        return self.colorizer(record)


class PrettyFormatter(DefaultFormatter):
    """pretty_repr를 사용해 message를 포매팅하며, 길이 제한을 제어하는 포매터"""

    def __init__(self, *args, max_string=None, max_length=None, use_json=False, **kwargs):
        super().__init__(*args, **kwargs)
        self._max_string = max_string
        self._max_length = max_length

    def _stringify(self, message):
        return pretty_repr(
            message,
            max_width=get_console().size.width,
            max_string=self._max_string,
            max_length=self._max_length,
        ).strip(" '\"")

    def format(self, record):
        self.set_record(record)
        if not (record.exc_info or record.exc_text or record.stack_info):
            original_msg = record.msg
            try:
                record.msg = self._stringify(original_msg)
                return super().format(record)
            finally:
                record.msg = original_msg
        return super().format(record)


logger = DefaultLogger("console_debug")
silence_logger = DefaultLogger("no_output_console")
request_logger = DefaultLogger("request_log")
celery_logger = DefaultLogger("celery_log")
