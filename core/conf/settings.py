import sys
import os
import time

from os import environ as env
from pathlib import Path

from django.db.models import Field
from django.templatetags.static import static
from django.utils.translation import gettext_lazy as _
from django.conf.locale.ko import formats as ko_formats

IS_RUNSERVER = "runserver" in sys.argv or sys.argv[0].endswith("uvicorn")

CURRENT_PATH = Path(__file__).resolve()
PROJECT_ROOT = CURRENT_PATH.parent.parent
BASE_DIR = PROJECT_ROOT.parent

if os.path.exists(".env"):
    import dotenv
    dotenv.load_dotenv()

SECRET_KEY = env.get("SECRET_KEY", " ")
DEBUG = env.get("DEBUG", "1") == "1"
IS_LOCAL = env.get("IS_LOCAL", "1") == "1"  # local에서 test할 때 사용, 배포 환경에서는 False로 설정
SHOW_DB_QUERY = env.get("SHOW_DB_QUERY", "0") == "1"
USE_OTP = env.get("USE_OTP", "0") == "1"

LOG_FILENAME = f"{env.get('LOG_FILENAME', 'general')}.log"
LOG_BASE_DIR = env.get("LOG_BASE_DIR", "log")
LOG_RETENTION_DAYS = env.get("LOG_RETENTION_DAYS", 30)

# formatting
ko_formats.DATE_FORMAT = "Y-m-d"
ko_formats.DATETIME_FORMAT = "Y-m-d H:i"
ko_formats.SHORT_DATE_FORMAT = "Y-m-d"
ko_formats.SHORT_DATETIME_FORMAT = "Y-m-d H:i"

USE_THOUSAND_SEPARATOR = True
NUMBER_GROUPING = 3
THOUSAND_SEPARATOR = ","

# db unique intergrity validation 메세지 변경
Field.default_error_messages.update({
    "unique": "이미 존재하는 %(field_label)s입니다.",
})

# 개발 및 배포 환경에 따른 설정
ALLOWED_HOSTS = [
    "backend",
    "localhost",
    "127.0.0.1",
]
CSRF_TRUSTED_ORIGINS = [f"http://{host}" for host in ALLOWED_HOSTS]
CSRF_TRUSTED_ORIGINS += [f"https://{host}" for host in ALLOWED_HOSTS]

if DEBUG:
    ALLOWED_HOSTS += ["*"]

CORS_ORIGIN_WHITELIST = CSRF_TRUSTED_ORIGINS

INSTALLED_APPS = [
    "core",
    "unfold",  # before django.contrib.admin
    # "unfold.contrib.filters",  # optional, if special filters are needed
    # "unfold.contrib.forms",  # optional, if special form elements are needed
    # "unfold.contrib.inlines",  # optional, if special inlines are needed

    # django default
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # libraries
    "django_cleanup.apps.CleanupConfig",  # filefield가 update 될 때 기존 파일 삭제
    "rest_framework",
    "django_ckeditor_5",
    "django_extensions",
]

PROJECT_APPS = [
    "user",
    "content",
    "fileserver",
]

INSTALLED_APPS += PROJECT_APPS


REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "core.lib.permissions.IsAuthenticated"
    ],
    "DEFAULT_PARSER_CLASSES": [
        "core.lib.parsers.RemoveEmptyValueJSONParser",
        "core.lib.parsers.RemoveEmptyValueFormParser",
        "core.lib.parsers.RemoveEmptyValueMultiPartParser",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "core.lib.throttles.GetMethodRateThrottle",
        "core.lib.throttles.PostMethodRateThrottle",
        "core.lib.throttles.PutMethodRateThrottle",
        "core.lib.throttles.DeleteMethodRateThrottle",
    ],
    "EXCEPTION_HANDLER": "core.handlers.views.list_to_string_exception_handler",
    "DATETIME_FORMAT": "%Y-%m-%d %H:%M",
}

if DEBUG:
    REST_FRAMEWORK["DEFAULT_SCHEMA_CLASS"] = "drf_spectacular.openapi.AutoSchema"
    INSTALLED_APPS += [
        "drf_spectacular_sidecar",
        "drf_spectacular",
    ]
    SPECTACULAR_SETTINGS = {
        "SWAGGER_UI_DIST": "SIDECAR",
        "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
        "REDOC_DIST": "SIDECAR",
    }

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.lib.middleware.LoggedInUserMiddleware",  # logger formatter에서 request를 받아오기 위해 사용
]

# local 또는 debug 모드일 때 RequestLogMiddleware 추가
if DEBUG or not IS_LOCAL:
    MIDDLEWARE.append("core.lib.middleware.RequestLogMiddleware")

ROOT_URLCONF = "core.conf.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(PROJECT_ROOT, "templates")],
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
            "loaders": [
                "django.template.loaders.filesystem.Loader",
                "django.template.loaders.app_directories.Loader",
            ],
        },
    },
]

WSGI_APPLICATION = "core.conf.wsgi.application"

# markdown 설정
MARTOR_ENABLE_CONFIGS = {
    "emoji": "false",       # to enable/disable emoji icons.
    "imgur": "true",        # to enable/disable imgur/custom uploader.
    "mention": "false",     # to enable/disable mention
    "jquery": "true",       # to include/revoke jquery (require for admin default django)
    "living": "true",       # to enable/disable live updates in preview
    "spellcheck": "false",  # to enable/disable spellcheck in form textareas
    "hljs": "true",         # to enable/disable hljs highlighting in preview
}

MARTOR_ENABLE_ADMIN_CSS = False

MARTOR_UPLOAD_PATH = f"images/uploads/{time.strftime('%Y/%m/%d/')}"
MARTOR_UPLOAD_URL = "uploader/"
MARTOR_MARKDOWNIFY_URL = "markdownify/"
MARTOR_SEARCH_USERS_URL = "search-user/"

MARTOR_ENABLE_LABEL = True
MAX_IMAGE_UPLOAD_SIZE = 5242880  # 5MB

# 데이터베이스 설정
if POSTGRES_DB := env.get("POSTGRES_DB", ""):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": POSTGRES_DB,
            "USER": env.get("POSTGRES_USER", ""),
            "PASSWORD": env.get("POSTGRES_PASSWORD", ""),
            "HOST": env.get("POSTGRES_HOST", ""),
            "PORT": env.get("POSTGRES_PORT", ""),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "core.lib.validators.PasswordValidator",
    },
]

AUTH_USER_MODEL = "user.User"

LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True

""" Celery 기본 설정 """
CELERY_TIMEZONE = TIME_ZONE
CELERY_ENABLE_UTC = True
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

DATE_FORMAT = "Y/m/d"
TIME_FORMAT = "H:i:s"
DATETIME_FORMAT = f"{DATE_FORMAT} {TIME_FORMAT}"
SHORT_DATE_FORMAT = "m/d"
SHORT_DATETIME_FORMAT = "m/d P"

LOCALE_PATHS = [os.path.join(PROJECT_ROOT, "locale")]

LANGUAGES = [("ko", "Korean")]

LOCAL_MEDIA_URL = "/api/fileserver/"
NGINX_MEDIA_URL = "/media/"
MEDIA_URL = LOCAL_MEDIA_URL if IS_RUNSERVER else NGINX_MEDIA_URL
MEDIA_DIR = "media"
MEDIA_ROOT = os.path.join(BASE_DIR, MEDIA_DIR)


""" sendfile 설정 """
SENDFILE_ROOT = MEDIA_ROOT
SENDFILE_URL = "/protected"
PROTECTED_URL_PREFIX = "/api/fileserver/protected/"

""" stream 설정 """
STREAM_MAX_LOAD_VOLUME = 4
STREAM_RANGE_HEADER_REGEX_PATTERN = r"bytes\s*=\s*(\d+)\s*-\s*(\d*)"

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "static"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "smtp.gmail.com"
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = env.get("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env.get("EMAIL_HOST_PASSWORD")
EMAIL_CODE_EXPIRED_MINUTES = 10
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER

LOGIN_URL = "/admin/login/"

""" 로깅 설정 """
LOGFILE = "log/general.log"
LOG_FILE_HANDLER_CLASS = "LogFileHandler" if IS_LOCAL else "WatchedFileHandler"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "require_debug_false": {
            "()": "django.utils.log.RequireDebugFalse"
        },
        "require_debug_true": {
            "()": "django.utils.log.RequireDebugTrue"
        },
    },
    "formatters": {
        "debug_console": {
            "()": "core.base.logger.ConsoleFormatter",
            "format":  ("[{levelname_summary}]: {message}" if IS_LOCAL else
                        "[{asctime}.{msecs:03.0f}] | {levelname:7} | [{filepath}:{lineno}|{funcName}()] | >> {message}"),
            "style": "{",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
        "console": {
            "()": "core.base.logger.DefaultFormatter",
            "format": "[{asctime}.{msecs:03.0f}] {message} | {userinfo}",
            "style": "{",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
        "simple": {
            "format": "{message}",
            "style": "{",
            "datefmt": "-"
        },
        "file": {
            "()": "core.base.logger.DefaultFormatter",
            "format": "[{asctime}] | {levelname:7} | [{filepath}:{lineno}|{funcName}()] | {userinfo} | >> {message}",
            "style": "{",
        },
        "request_console": {
            "()": "core.base.logger.PrettyFormatter",
            "format": "{message}",
            "style": "{",
            "max_string": 200,
        },
        "request_file": {
            "()": "core.base.logger.PrettyFormatter",
            "format": "[{asctime}] | {levelname:7} | {userinfo} | >> {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "core.base.logger.DefaultLogHandler",
            "formatter": "console",
            "level": "DEBUG"
        },
        "no_output_console": {
            "class": "core.base.logger.NoOutputLogHandler",
            "formatter": "console"
        },
        "debug_console": {
            "class": "core.base.logger.ConsoleLogHandler",
            "formatter": "debug_console",
            "level": "DEBUG"
        },
        "request_log": {
            "class": "core.base.logger.DefaultLogHandler",
            "formatter": "request_console",
            "level": "DEBUG"
        },
        "request_file": {
            "class": f"core.base.logger.{LOG_FILE_HANDLER_CLASS}",
            "formatter": "request_file",
            "level": "DEBUG",
        },
        "sql_query": {
            "class": "core.base.logger.DefaultLogHandler",
            "formatter": "simple",
            "level": "DEBUG"
        },
        "file": {
            "class": f"core.base.logger.{LOG_FILE_HANDLER_CLASS}",
            "formatter": "file",
            "level": "DEBUG",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["no_output_console"]
        },
        "django.server": {
            "handlers": ["console", "file"]
        },
        "django.request": {
            "handlers": ["console", "file"]
        },
        "celery_log": {
            "level": "INFO",
            "handlers": ["console"],
            "propagate": False,
        },
        "console_debug": {
            "level": "DEBUG" if DEBUG else "INFO",
            "handlers": ["debug_console", "file"]
        },
        "request_log": {
            "level": "DEBUG",
            "handlers": ["request_log", "request_file"]
        },
    },
}

if SHOW_DB_QUERY:
    LOGGING["loggers"]["django.db.backends"] = {
        "handlers": ["sql_query"],
        "level": "DEBUG",
        "propagate": False,
    }

if SENTRY_DSN := env.get("SENTRY_DSN", ""):
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration
    # from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.utils import get_git_revision

    SENTRY_TRACE_TOKEN = env.get("SENTRY_TRACE_TOKEN", "")
    SENTRY_ENV = env.get("SENTRY_ENVIRONMENT", "dev")
    TRACES_SAMPLE_RATE = float(env.get("TRACES_SAMPLE_RATE", 1.0))
    SAMPLE_RATE = float(env.get("SAMPLE_RATE", 1.0))
    PROFILES_SAMPLE_RATE = 1.0 if SENTRY_ENV == "prod" else None

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[
            DjangoIntegration(),
            # CeleryIntegration(),
        ],
        release=get_git_revision(),
        environment=SENTRY_ENV,
        send_default_pii=True,
        traces_sample_rate=TRACES_SAMPLE_RATE,
        sample_rate=SAMPLE_RATE,
        profiles_sample_rate=PROFILES_SAMPLE_RATE,
    )

""" Redis 캐시 설정"""
if REDIS_HOST := env.get("REDIS_HOST", ""):
    url = REDIS_HOST

    if REDIS_USERNAME := env.get("REDIS_USERNAME", ""):
        url = f"{REDIS_USERNAME}@{url}"

        if REDIS_PASSWORD := env.get("REDIS_PASSWORD", ""):
            url = f"{REDIS_PASSWORD}@{url}"

    REDIS_PASSWORD = env.get("REDIS_PASSWORD", "")

    host = f"redis://{url}:6379"
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": host,
        }
    }
    INSTALLED_APPS.append("cacheops")
    CACHEOPS_REDIS = host
    CACHEOPS_DEFAULTS = {"timeout": 60 * 15}
    CACHEOPS = {f"{x}.*": {"ops": ("fetch", "get")} for x in PROJECT_APPS}
    CACHEOPS = CACHEOPS | {
        "auth.user": {"ops": "get", "timeout": 60*15},
        "auth.*": {"ops": ("fetch", "get"), "timeout": 60*60},
        "*.*": {}
    }

else:
    CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    }

if RABBITMQ_HOST := env.get("RABBITMQ_HOST", ""):
    RABBITMQ_PROTOCOL = env.get("RABBITMQ_PROTOCOL", "amqp")
    RABBITMQ_PORT = env.get("RABBITMQ_PORT", "5672")
    RABBITMQ_USER = env.get("RABBITMQ_USER", "")
    RABBITMQ_PASSWORD = env.get("RABBITMQ_PASSWORD", "")

    if RABBITMQ_USER and RABBITMQ_PASSWORD:
        CELERY_BROKER_URL = f"{RABBITMQ_PROTOCOL}://{RABBITMQ_USER}:{RABBITMQ_PASSWORD}@{RABBITMQ_HOST}:{RABBITMQ_PORT}"
    elif RABBITMQ_USER:
        CELERY_BROKER_URL = f"{RABBITMQ_PROTOCOL}://{RABBITMQ_USER}@{RABBITMQ_HOST}:{RABBITMQ_PORT}"
    else:
        CELERY_BROKER_URL = f"{RABBITMQ_PROTOCOL}://{RABBITMQ_HOST}:{RABBITMQ_PORT}"

""" CKEditor 설정 """
CKEDITOR_5_CUSTOM_CSS = "ckeditor/main.css"
CKEDITOR_5_UPLOAD_FILE_TYPES = ["jpeg", "jpg", "png", "gif", "bmp", "webp", "tiff", "avif"]
CKEDITOR_5_FILE_STORAGE = "core.lib.storages.CkeditorStorage"
CKEDITOR_5_CONFIGS = {
    "default": {
        "toolbar": [
            "heading", "font",
            "|",
            "bold", "italic", "underline", "strikethrough",
            "|",
            "alignment", "blockQuote", "code", "link",
            "|",
            "bulletedList", "numberedList",
            "|",
            "insertTable",
            "-", "|",
            "fontColor", "fontBackgroundColor",
            "|",
            "undo", "redo",
        ],
        "image": {
            "toolbar": [
                "imageTextAlternative",
                "|",
                "imageStyle:alignLeft", "imageStyle:alignRight", "imageStyle:alignCenter", "imageStyle:side",
                "|"
            ],
            "styles": ["full", "side", "alignLeft", "alignRight", "alignCenter"],
        },
        "table": {
            "contentToolbar": [
                "tableColumn",
                "tableRow",
                "mergeTableCells",
                # "tableProperties",
                # "tableCellProperties"
            ],
        },
        "heading": {
            "options": [
                {"model": "paragraph", "title": "Normal", "class": "ck-heading_paragraph"},
                {"model": "heading3", "view": "h3", "title": "Heading 3", "class": "ck-heading_heading3"},
                {"model": "heading2", "view": "h2", "title": "Heading 2", "class": "ck-heading_heading2"},
                {"model": "heading1", "view": "h1", "title": "Heading 1", "class": "ck-heading_heading1"},
            ]
        },
    },
}

""" unfold 설정 """
# https://unfoldadmin.com/docs/configuration/settings/
UNFOLD = {
    "SITE_TITLE": "관리자",
    "SITE_HEADER": " ",
    "SITE_ICON": lambda request: static("icon.svg"),
    "SITE_FAVICONS": [
        {
            "rel": "icon",
            "href": lambda request: static("favicon.svg"),
        },
    ],
}
