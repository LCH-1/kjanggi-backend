import time
import json
import threading
import uuid

from django.conf import settings

from rest_framework.status import is_server_error

from core.base.logger import request_logger as logger
from core.lib.utils import get_client_ip

MEDIA_URL = settings.MEDIA_URL
local = threading.local()


class RequestLogMiddleware:
    """Request / Response logging"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.time()
        request_id = str(uuid.uuid4())

        log_data = self._get_request_log_data(request, request_id)

        full_path = request.get_full_path()
        is_logging = self._should_log_request(full_path, request)

        if is_logging:
            log_data["request_body"] = self._get_request_body(request)

        logger.info(log_data)

        response = self.get_response(request)
        self._log_response(request, response, is_logging, start_time, request_id)

        return response

    def _get_request_log_data(self, request, request_id):
        return {
            "type": "request",
            "request_id": request_id,
            "remote_address": get_client_ip(request),
            "request_method": request.method,
            "request_path": request.get_full_path(),
            "content_type": request.content_type,
        }

    def _should_log_request(self, full_path, request):
        user_agent = request.headers.get("user_agent", "")
        referrer = request.META.get("HTTP_REFERER", "")

        return (
            full_path.startswith("/api/")
            and (MEDIA_URL == "/" or (MEDIA_URL not in full_path))
            and "insomnia" not in user_agent
            and "Postman" not in user_agent
            and ("swagger" not in referrer and "redoc" not in referrer)
        )

    def _get_request_body(self, request):
        try:
            if request.body:
                req_body = json.loads(request.body.decode("utf-8"))
            else:
                req_body = {}
        except:
            req_body = self._get_request_post_data(request)

        return self._mask_password(req_body)

    def _get_request_post_data(self, request):
        req_body = {}
        for k, v in request.POST.items():
            req_body[k] = v if isinstance(v, str) else v[0] if len(v) == 1 else v

        req_body["request_files"] = request.FILES.dict()
        return req_body

    def _mask_password(self, req_body):
        for key in req_body:
            if isinstance(key, str) and "password" in key.lower():
                req_body[key] = "#### Password ####"
        return req_body

    def _log_response(self, request, response, is_logging, start_time, request_id):
        response_log = {
            "type": "response",
            "request_id": request_id,
            "status": response.status_code,
            "user_info": str(request.user),
            "runtime": time.time() - start_time,
        }
        if is_logging and not is_server_error(response.status_code):
            try:
                response_log["response_body"] = json.loads(response.content.decode())
            except:
                response_log["response_body"] = ""

        logger.info(response_log)


class LoggedInUserMiddleware:
    """user info를 logging 하기 위해 사용"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        setattr(local, "django_request", request)
        return self.get_response(request)
