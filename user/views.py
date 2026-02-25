import random

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.hashers import check_password
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import action

from drf_spectacular.utils import extend_schema

from core.handlers import viewsets
from core.base.logger import logger

from user.models import User, EmailVerification
from user.serializers import UserSerializer, EmailVerificationSerializer
from user.utils import email_verify, send_mail


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.none()
    serializer_class = UserSerializer

    def get_permissions(self):
        if self.action in ["retrieve", "update", "destroy"]:
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        editable_fields = [
            "fullname"
        ]

        data = request.data.copy()
        data = {x: data_ for x in editable_fields if (data_ := data.get(x))}

        instance = self.get_object()
        serializer = self.get_serializer(instance, data=data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)

    def _send_code(self, request, email):
        EmailVerification.objects.filter(email=email).delete()
        serializer = EmailVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email_verification, __ = EmailVerification.objects.get_or_create(email=email)
        email_verification.code = random.randint(100000, 999999)
        email_verification.expired_time = timezone.now() + timedelta(minutes=settings.EMAIL_CODE_EXPIRED_MINUTES)
        email_verification.save()

        logger.debug(email_verification.code)

        send_mail(
            to=[email_verification.email],
            title=_("이메일 인증번호입니다."),
            content=_("인증번호 : {code}").format(code=email_verification.code),
        )

        return Response({"message": _("코드 전송 완료")}, status=status.HTTP_200_OK)

    @extend_schema(request=EmailVerificationSerializer)
    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def send_code(self, request):
        email = request.data.get("email")

        if User.objects.filter(email=email).exists():
            return Response({"error": _("이미 등록된 이메일입니다.")}, status=status.HTTP_400_BAD_REQUEST)

        return self._send_code(request, email)

    @extend_schema(request=EmailVerificationSerializer)
    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def send_find_code(self, request):
        email = request.data.get("email")

        if not User.objects.filter(email=email).exists():
            return Response({"error": _("가입되지 않은 사용자입니다.")}, status=status.HTTP_400_BAD_REQUEST)

        return self._send_code(request, email)

    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def verify(self, request):
        data = request.data
        email = data.get("email")
        code = data.get("code")

        is_email_verify, message = email_verify(email, code)

        if not is_email_verify:
            return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"message": _("이메일 인증 완료")}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], permission_classes=[AllowAny])
    def login(self, request):
        user = authenticate(request, **request.data)
        if not user:
            return Response({"error": _("존재하지 않는 계정이거나 비밀번호가 일치하지 않습니다.")},
                            status=status.HTTP_400_BAD_REQUEST)

        login(request, user)

        return Response({"message": _("로그인 성공")}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["delete"], permission_classes=[IsAuthenticated])
    def logout(self, request):
        logout(request)

        return Response({"message": _("로그아웃 성공")}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["put"], permission_classes=[AllowAny])
    def change_password(self, request, *args, **kwargs):
        """비밀번호 변경"""
        user = request.user
        data = request.data

        old_password = data.get("old_password")
        password = data.get("password")
        if not check_password(old_password, user.password):
            return Response({"error": _("기존 비밀번호가 일치하지 않습니다.")}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(password)
        user.save()
        login(request, user)

        return Response({"message": _("비밀번호 변경 성공")})

    @action(detail=False, methods=["put"], permission_classes=[AllowAny])
    def reset_password(self, request, *args, **kwargs):
        email = request.data.get("email")
        try:
            user = User.objects.get(email=email)
        except:
            return Response({"error": _("존재하지 않는 이메일 주소입니다.")}, status=status.HTTP_400_BAD_REQUEST)

        code = request.data.pop("code", "")

        if not code:
            return Response({"error": _("인증 코드를 입력해주세요.")}, status=status.HTTP_400_BAD_REQUEST)

        is_email_verify, message = email_verify(email, code)

        if not is_email_verify:
            return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)

        password = request.data.get("password")
        user.set_password(password)
        user.save()

        return Response({"message": _("비밀번호 변경 성공")}, status=status.HTTP_200_OK)
