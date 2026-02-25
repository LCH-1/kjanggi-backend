import random
import string
import uuid

from django.db.models.functions import Lower
from django.db.models import Q
from django.conf import settings
from django.contrib.auth.models import BaseUserManager, AbstractBaseUser
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

from core.lib.validators import USERNAME_VALIDATOR
from core.db import models


class UserDeleteMixin:
    def _process_delete(self, user):
        now = f"{timezone.now().strftime('%Y-%m-%d_%H:%M:%S')}:UTC+00:00"
        # user.deleted_username = user.username
        # user.username = f"{user.username}|{now}|{models.id_generator()}"
        # user.save(update_fields=["username", "deleted_username"])
        user.deleted_email = user.email
        user.email = f"{user.email}|{now}|{models.id_generator()}"
        user.save(update_fields=["email", "deleted_email"])
        models.soft_delete(user)


class UserSoftDeleteQuerySet(UserDeleteMixin, models.SoftDeleteQuerySet):
    def delete(self):
        for user in self:
            self._process_delete(user)


class UserManager(models.SoftDeleteManagerMixin, BaseUserManager):
    def create_user(self, password=None, **kwargs):
        user = self.model(**kwargs)
        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, **kwargs):
        user = self.create_user(**kwargs)
        user.is_staff = True
        user.fullname = "admin"
        user.nickname = f"admin_{''.join(random.choices(string.ascii_letters, k=10))}"
        user.save(using=self._db)

        return user


class User(UserDeleteMixin, models.SoftDeleteModel, AbstractBaseUser):
    # username = models.CharField(_("아이디"), max_length=100, unique=True, validators=[USERNAME_VALIDATOR])
    # deleted_username = models.CharField(_("삭제된 아이디"), max_length=100, null=True, blank=True, default=None)
    email = models.EmailField(_("이메일"), unique=True)
    deleted_email = models.EmailField(_("삭제된 이메일"), null=True, blank=True, default=None)
    password = models.CharField(_("비밀번호"), max_length=128)
    fullname = models.CharField(_("이름"), max_length=50)
    nickname = models.CharField(_("닉네임"), max_length=50)

    is_active = models.BooleanField(_("계정 활성화 여부"), default=True)
    is_staff = models.BooleanField(_("admin 여부"), default=False)

    if settings.USE_OTP:
        import pyotp
        otp_key = models.CharField(_("OTP 키"), max_length=256, default=pyotp.random_base32())

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager.from_queryset(UserSoftDeleteQuerySet)()

    class Meta:
        verbose_name = "사용자"
        verbose_name_plural = verbose_name
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                Lower("nickname"),
                condition=Q(is_deleted=False),
                name="uq_alive_nickname",
            ),
        ]

    def delete(self, *args, **kwargs):
        self._process_delete(self)

    def has_perm(self, perm, obj=None):
        return not self.is_deleted

    def has_module_perms(self, perm, obj=None):
        return not self.is_deleted

    def __str__(self):
        return f"{self.email} / {self.created_at}"


class EmailVerification(models.SoftDeleteModel):
    email = models.EmailField(_("이메일"))
    code = models.PositiveIntegerField(_("인증 코드"), null=True)
    expired_time = models.DateTimeField(_("만료 시간"), null=True)

    class Meta:
        verbose_name = "이메일 인증"
        verbose_name_plural = verbose_name
        ordering = ["-expired_time"]

    def __str__(self):
        return f"{self.email}"
