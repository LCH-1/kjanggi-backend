from django.utils.translation import gettext_lazy as _

from rest_framework.permissions import AllowAny
from rest_framework.permissions import BasePermission as DjangoBasePermission
from rest_framework.exceptions import APIException
from rest_framework import status


class GenericAPIException(APIException):
    def __init__(self, status_code, detail=None, code=None):
        self.status_code = status_code
        super().__init__(detail=detail, code=code)


class BasePermission(DjangoBasePermission):
    message = _("접근 권한이 없습니다.")


def check_login(safe_methods=None):
    """
    사용자의 로그인 여부를 체크하는 decorator
    kwargs:
        safe_methods(optional): 권한에 상관 없이 허용할 http method 지정
    """
    def decorator(func):
        def wrapper(self, request, view):
            # 사용자 login 체크
            if request.method in safe_methods or \
               request.user and request.user.is_authenticated:
                return func(self, request, view)

            raise GenericAPIException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": _("서비스를 이용하기 위해 로그인 해주세요.")}
            )

        return wrapper

    if callable(safe_methods):
        func, safe_methods = safe_methods, []
        return decorator(func)

    safe_methods = safe_methods or []
    return decorator


class IsAuthenticated(BasePermission):
    """로그인 한 사용자만 사용 가능"""
    @check_login
    def has_permission(self, request, view):
        return True


class IsAuthenticatedOrCreateOnly(BasePermission):
    """로그인 한 사용자가 아니라면 생성만 가능"""

    @check_login(safe_methods=["POST"])
    def has_permission(self, request, view):
        return True


class IsAdminUser(BasePermission):
    """admin 사용자만 접근 가능"""

    @check_login
    def has_permission(self, request, view):
        return bool(request.user.is_staff)
