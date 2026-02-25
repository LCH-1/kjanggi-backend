from django_ckeditor_5.fields import CKEditor5Field

from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from rest_framework import serializers
from rest_framework.serializers import (
    BaseSerializer, SerializerMethodField,
    HiddenField, CurrentUserDefault
)
from rest_framework.exceptions import ErrorDetail, ValidationError

from core.db import models
from core.db.fields import (
    FileField, CharField, BooleanField, DateField, DateTimeField,
    TimeField, DurationField, EmailField, IntegerField, FloatField,
    ChoiceField, URLField, UUIDField, JSONField,
    PrimaryKeyRelatedField, PrimaryKeyRelatedWriteField,
    WritableListSerializerMethodField, WritableSerializerMethodField
)


class ResponseErrorSerializerMixin:
    """
    error response 시 list가 아닌 string 형태로 반환
    """

    def is_valid(self, *, raise_exception=False, keep_origin=False):
        if keep_origin:
            return super().is_valid(raise_exception=raise_exception)

        assert hasattr(self, "initial_data"), (
            "Cannot call `.is_valid()` as no `data=` keyword argument was "
            "passed when instantiating the serializer instance."
        )

        if not hasattr(self, "_validated_data"):
            try:
                self._validated_data = self.run_validation(self.initial_data)
            except ValidationError as exc:
                self._validated_data = {}
                self._errors = exc.detail
            else:
                self._errors = {}

        if self._errors:
            first_error = next(iter(self._errors.values()))
            if isinstance(first_error, list):
                first_error = first_error[0]
            elif isinstance(first_error, dict):
                first_error = next(iter(first_error.values()))
            else:
                first_error = str(first_error)

            self._errors = {
                "error": first_error
            }

            if raise_exception:
                raise ValidationError(self.errors)

        return not bool(self._errors)


class Serializer(ResponseErrorSerializerMixin, serializers.Serializer):
    def create(self, validated_data):
        pass

    def update(self, instance, validated_data):
        pass


class ModelSerializer(ResponseErrorSerializerMixin, serializers.ModelSerializer):
    """
    default error message 및 커스텀 옵션들을 적용하기 위해 serializer field mapping 재정의
    """
    serializer_field_mapping = {
        **serializers.ModelSerializer.serializer_field_mapping,
        models.BooleanField: BooleanField,
        models.CharField: CharField,
        models.DateField: DateField,
        models.DurationField: DurationField,
        models.DateTimeField: DateTimeField,
        models.EmailField: EmailField,
        models.FileField: FileField,
        models.FloatField: FloatField,
        models.IntegerField: IntegerField,
        models.PositiveIntegerField: IntegerField,
        models.TextField: CharField,
        models.TimeField: TimeField,
        models.URLField: URLField,
        models.UUIDField: UUIDField,
        models.JSONField: JSONField,
        CKEditor5Field: CharField
    }

    serializer_related_field = PrimaryKeyRelatedField
    serializer_choice_field = ChoiceField

    def get_fields(self):
        fields = super().get_fields()

        if not hasattr(self, "created_at") and "created_at" not in getattr(self, "_declared_fields", {}):
            fields.pop("created_at", None)

        fields.pop("updated_at", None)
        fields.pop("is_deleted", None)
        fields.pop("deleted_at", None)

        return fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data.pop("order", None)

        return data


class ListSerializer(serializers.ListSerializer):
    def update(self, instance, validated_data):
        pass


class RawListSerializer(ListSerializer):
    @property
    def data(self):
        return super(serializers.ListSerializer, self).data


# pylint: disable-next=abstract-method
class PrevNextMixin(serializers.Serializer):
    prev = serializers.SerializerMethodField()
    next = serializers.SerializerMethodField()

    def _prev_next_base_queryset(self):
        return self.Meta.model.objects.all()

    def _prev_next_payload(self, obj):
        return {
            "id": obj.id,
            "title": obj.title,
            "created_at": obj.created_at,
        }

    def _ordering(self):
        ordering = [
            o for o in self.Meta.model._meta.ordering
            if isinstance(o, str) and o and o != "?" and "__" not in o.lstrip("-")
        ]
        if not any(o.lstrip("-") == "pk" for o in ordering):
            ordering.append(("-" if ordering[0].startswith("-") else "") + "pk")
        return ordering

    def _neighbor_q(self, obj, is_next):
        q, eq_prefix = Q(), Q()
        for term in self._ordering():
            desc = term.startswith("-")
            field = term[1:] if desc else term
            value = obj.pk if field == "pk" else getattr(obj, field)
            op = ("lt" if desc else "gt") if is_next else ("gt" if desc else "lt")
            q |= eq_prefix & Q(**{f"{field}__{op}": value})
            eq_prefix &= Q(**{field: value})
        return q

    def _get_neighbor(self, obj, is_next):
        n = (
            self._prev_next_base_queryset()
            .exclude(pk=obj.pk)
            .filter(self._neighbor_q(obj, is_next))
            .order_by(*self._ordering())
            .first()
        )
        return None if n is None else self._prev_next_payload(n)

    def get_prev(self, obj):
        return self._get_neighbor(obj, is_next=False)

    def get_next(self, obj):
        return self._get_neighbor(obj, is_next=True)
