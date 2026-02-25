import re

from django.utils.deconstruct import deconstructible
from django.utils.translation import gettext_lazy as _
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError

PHONE_VALIDATOR = RegexValidator(regex=r"010\d{8}$",
                                 message=_("올바른 핸드폰 번호를 입력해주세요."),
                                 code="invalid")


def username_validator(value):
    if not 5 <= len(value) <= 20:
        raise ValidationError(_("아이디는 5~20자 이내여야 합니다."), code="invalid")
    if not re.fullmatch(r"[a-z0-9.]+", value):
        raise ValidationError(_("아이디는 영문 소문자, 숫자, 마침표(.)로만 이루어져야 합니다."), code="invalid")
    if value[0] == "." or value[-1] == ".":
        raise ValidationError(_("아이디의 첫 글자와 마지막 글자는 마침표가 될 수 없습니다."), code="invalid")


USERNAME_VALIDATOR = username_validator


class PasswordValidator:
    invalid_message = _("영문, 숫자, 특수문자로 이루어진 8~20자리의 비밀번호를 입력해주세요.")
    regex = r"^(?=.*[A-Za-z])(?=.*\d)(?=.*[\W_])[A-Za-z\d\W_]{8,20}$"
    code = "invalid"

    def validate(self, password, user=None):
        if not re.match(self.regex, password):
            raise ValidationError(
                self.invalid_message,
                code=self.code,
            )

    def get_help_text(self):
        return self.invalid_message


def validate_birth_year(value):
    if value == 0:
        return
    if 1950 <= value <= 2020:
        return
    raise ValidationError("생년은 0000 또는 1950~2020 사이만 가능합니다.")


@deconstructible
class ValueRangeValidator:
    def __init__(self, min_value, max_value):
        self._min_validator = MinValueValidator(min_value)
        self._max_validator = MaxValueValidator(max_value)

    def __call__(self, value):
        self._min_validator(value)
        self._max_validator(value)
