from django.utils.encoding import force_str
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import RegexValidator

from rest_framework import fields, relations
from rest_framework.exceptions import ValidationError

from core.db import models
from core.lib.utils import ul, yi, wa, en


class DefaultErrorMessageMixin:
    """
    rest framework에서 사용되는 error message에
    field의 verbose_name, capital_verbose_name, 한글 조사 추가 지원
    """
    default_error_messages = {
        "required": _("{capital_verbose_name}의 입력이 필요합니다."),
        "null": _("{verbose_name}{{은}} 비어 있을 수 없습니다."),
        "blank": _("{verbose_name}{{은}} 비어 있을 수 없습니다."),
    }

    def run_validators(self, value):
        for validator in self.validators:
            try:
                if getattr(validator, "requires_context", False):
                    validator(value, self)
                else:
                    validator(value)
            except (ValidationError, DjangoValidationError) as exc:
                if hasattr(exc, "code"):
                    if isinstance(validator, RegexValidator):
                        raise ValidationError(validator.message, code=exc.code) from exc

                    self.fail(exc.code, **exc.params)

                else:
                    raise ValidationError(exc.detail) from exc

    def bind(self, field_name, parent):
        super().bind(field_name, parent)

        # verbose_name과 capital_verbose_name의 생성 로직 단순화
        self.verbose_name = f"{self.label[0].lower()}{self.label[1:]}" if self.label else ""
        self.capital_verbose_name = force_str(self.label) if self.label else ""

        # custom_format_mapping을 생성할 때 반복적으로 사용되는 값을 한 번만 가져와서 사용
        self.custom_format_mapping = {
            "{verbose_name}": self.verbose_name,
            "{capital_verbose_name}": self.capital_verbose_name,
            "{{을}}": ul(self.verbose_name),
            "{{이}}": yi(self.verbose_name),
            "{{은}}": en(self.verbose_name),
            "{{과}}": wa(self.verbose_name),
        }

    def fail(self, key, **kwargs):
        """
        error_messages에 정의되지 않은 key를 사용할 때 에러 발생
        """
        if not (msg := self.error_messages.get(key, None)):
            class_name = self.__class__.__name__
            msg = fields.MISSING_ERROR_MESSAGE.format(class_name=class_name, key=key)
            raise AssertionError(msg)

        # custom_format_mapping을 통해 메시지 포맷팅
        for str_, val in self.custom_format_mapping.items():
            msg = msg.replace(str_, val)

        message_string = msg.format(**kwargs)

        raise ValidationError(message_string, code=key)


class FileField(DefaultErrorMessageMixin, fields.FileField):
    default_error_messages = {
        "required": _("{verbose_name} 파일이 제출되지 않았습니다."),
        "invalid": _("제출된 {verbose_name} 데이터가 파일이 아닙니다. 양식의 인코딩 유형을 확인하세요."),
        "no_name": _("{verbose_name} 파일 이름을 확인할 수 없습니다."),
        "empty": _("제출된 {verbose_name} 파일이 비어 있습니다."),
        "max_length": _("{verbose_name} 파일 이름이 최대 {max_length}자 이하인지 확인하세요 (현재 {length}자)."),
    }

    def to_representation(self, value):
        try:
            return value.url
        except (AttributeError, ValueError):
            return None


class CharField(DefaultErrorMessageMixin, fields.CharField):
    default_error_messages = {
        "required": _("{verbose_name}{{을}} 입력해주세요."),
        "invalid": _("유효한 {verbose_name} 문자열이 아닙니다."),
        "max_length": _("{verbose_name}{{은}} {limit_value}자 이하로 입력해야 합니다."),
        "min_length": _("{verbose_name}{{은}} 최소 {limit_value}자 이상 입력해야 합니다."),
    }


class BooleanField(DefaultErrorMessageMixin, fields.BooleanField):
    default_error_messages = {
        "invalid": _("{capital_verbose_name}{{은}} 유효한 불리언이어야 합니다.")
    }


class DateField(DefaultErrorMessageMixin, fields.DateField):
    default_error_messages = {
        "invalid": _("{capital_verbose_name}의 시간이 잘못된 형식입니다. 대신 다음 형식 중 하나를 사용하세요: {format}."),
        "datetime": _("{capital_verbose_name}{{은}} 날짜를 예상했지만 datetime을 받았습니다.")
    }


class DateTimeField(DefaultErrorMessageMixin, fields.DateTimeField):
    default_error_messages = {
        "invalid": _("{capital_verbose_name}의 형식이 잘못되었습니다. 대신 다음 형식 중 하나를 사용하세요: {format}."),
        "date": _("{verbose_name} datetime을 예상했지만 날짜를 받았습니다."),
        "make_aware": _("시간대 {timezone}에 대한 유효하지 않은 {verbose_name} 날짜입니다."),
        "overflow": _("{capital_verbose_name} 날짜 값이 범위를 벗어났습니다.")
    }


class TimeField(DefaultErrorMessageMixin, fields.TimeField):
    default_error_messages = {
        "invalid": _("{capital_verbose_name}의 시간이 잘못된 형식입니다. 대신 다음 형식 중 하나를 사용하세요: {format}."),
    }


class DurationField(DefaultErrorMessageMixin, fields.DurationField):
    default_error_messages = {
        "invalid": _("{capital_verbose_name}의 기간 형식이 잘못되었습니다. 대신 다음 형식 중 하나를 사용하세요: {format}."),
        "max_value": _("{verbose_name} 값이 {limit_value} 이하인지 확인하세요."),
        "min_value": _("{verbose_name} 값이 {limit_value} 이상인지 확인하세요."),
    }


class EmailField(DefaultErrorMessageMixin, fields.EmailField):
    default_error_messages = {
        "invalid": _("유효한 이메일 주소를 입력하세요.")
    }


class IntegerField(DefaultErrorMessageMixin, fields.IntegerField):
    default_error_messages = {
        "invalid": _("유효한 {verbose_name} 정수가 필요합니다."),
        "max_value": _("{verbose_name} 값이 {limit_value} 이하인지 확인하세요."),
        "min_value": _("{verbose_name} 값이 {limit_value} 이상인지 확인하세요."),
        "max_string_length": _("{capital_verbose_name} 문자열 값이 너무 큽니다.")
    }


class FloatField(DefaultErrorMessageMixin, fields.FloatField):
    default_error_messages = {
        "invalid": _("유효한 {verbose_name} 숫자가 필요합니다."),
        "max_value": _("{verbose_name} 값이 {limit_value} 이하인지 확인하세요."),
        "min_value": _("{verbose_name} 값이 {limit_value} 이상인지 확인하세요."),
        "max_string_length": _("{capital_verbose_name} 문자열 값이 너무 큽니다.")
    }


class URLField(DefaultErrorMessageMixin, fields.URLField):
    default_error_messages = {
        "invalid": _("유효한 {verbose_name} URL을 입력하세요.")
    }


class ChoiceField(DefaultErrorMessageMixin, fields.ChoiceField):
    default_error_messages = {
        "invalid_choice": _("{input}{{은}} {verbose_name}에서 유효한 선택이 아닙니다.")
    }


class UUIDField(DefaultErrorMessageMixin, fields.UUIDField):
    default_error_messages = {}


class JSONField(DefaultErrorMessageMixin, fields.JSONField):
    default_error_messages = {}


class WritableSerializerMethodField(fields.SerializerMethodField):
    def __init__(self, method_name=None, **kwargs):
        super().__init__(method_name, **kwargs)
        self.read_only = False

    def to_internal_value(self, data):
        model = self.parent.Meta.model
        field = getattr(model, self.field_name).field

        if isinstance(field, (models.ForeignKey, models.OneToOneField)):
            fk_model = field.remote_field.model
            try:
                data = fk_model.objects.get(pk=data)
            except fk_model.DoesNotExist as e:
                raise ValidationError(_("올바르지 않은 {field} 입니다.").format(field=field.verbose_name)) from e

        elif isinstance(field, models.ManyToManyField):
            fk_model = field.remote_field.model
            queryset = fk_model.objects.filter(pk__in=data)
            if len(data) != queryset.count():
                raise ValidationError(_("올바르지 않은 {field} 입니다.").format(field=field.verbose_name))

            data = queryset

        return {self.field_name: data}


class PrimaryKeyRelatedField(DefaultErrorMessageMixin, relations.PrimaryKeyRelatedField):
    default_error_messages = {
        "required": _("{capital_verbose_name}의 입력이 필요합니다."),
        "does_not_exist": "유효하지 않은 {verbose_name} pk '{pk_value}' - 객체가 존재하지 않습니다.",
        "incorrect_type": "잘못된 {verbose_name} 타입입니다. 예상된 pk 값: {data_type}",
    }

    def __init__(self, **kwargs):
        self.serializer = kwargs.pop("serializer", None)
        super().__init__(**kwargs)

    def use_pk_only_optimization(self):
        return self.serializer is None

    def to_representation(self, value):
        if self.serializer:
            return self.serializer(value).data

        return super().to_representation(value)


class PrimaryKeyRelatedWriteField(relations.PrimaryKeyRelatedField):
    def __new__(cls, *args, **kwargs):
        kwargs["write_only"] = True
        return super().__new__(cls, *args, **kwargs)

    def __init__(self, model, **kwargs):
        filter_query = kwargs.pop("filter_query", {})
        kwargs["queryset"] = model.objects.filter(**filter_query)
        super().__init__(**kwargs)


class WritableListSerializerMethodField(fields.SerializerMethodField, fields.ListField):
    def __init__(self, method_name=None, **kwargs):
        super().__init__(method_name, **kwargs)
        self.read_only = False

    def to_internal_value(self, data):
        return {self.field_name: data}
