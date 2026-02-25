import os
import json
import inspect
import asyncio
import uuid
import functools

from django_ckeditor_5.fields import CKEditor5Field

from django.db import models, IntegrityError, transaction
from django.db.models import (
    SET_NULL, CASCADE, PROTECT, RESTRICT, UniqueConstraint, Manager,
    F, Q, Avg, Sum, Count, QuerySet, Max
)
from django.db.models.base import ModelBase as DjangoBaseModel
from django.core import checks, validators
from django.core.exceptions import ValidationError
from django.core.exceptions import ObjectDoesNotExist as DoesNotExist
from django.conf import settings
from django.template.defaultfilters import filesizeformat
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

MODEL_MAPPING = {}


def SOFT_DELETE_SET_NULL(collector, field, sub_objs, using):
    for obj in sub_objs.iterator(chunk_size=200):
        soft_delete(obj)

    if not field.null:
        raise IntegrityError(
            f"{field.model.__name__}.{field.name} is not nullable, "
            "cannot keep soft-deleted rows when parent is hard-deleted."
        )

    sub_objs.using(using).update(**{field.name: None})


def _has_is_deleted_false(q):
    if not isinstance(q, Q):
        return False
    stack = [q]
    while stack:
        cur = stack.pop()
        for child in cur.children:
            if isinstance(child, Q):
                stack.append(child)
            else:
                lookup, value = child
                if lookup == "is_deleted" and value is False:
                    return True
    return False


def _wrap_softdelete_unique(c):
    _, args, kwargs = c.deconstruct()
    cond = kwargs.get("condition")
    if cond is None:
        kwargs["condition"] = Q(is_deleted=False)
    elif not _has_is_deleted_false(cond):
        kwargs["condition"] = cond & Q(is_deleted=False)
    return UniqueConstraint(*args, **kwargs)


def id_generator():
    return uuid.uuid4().hex


def _is_soft_deletable_instance(obj):
    """
    obj가 soft delete 필드(is_deleted, deleted_at)를 가진 인스턴스인지 판단.
    (상속 구조가 꼬여도 필드 존재로 판단하는 게 제일 튼튼함)
    """
    return hasattr(obj, "is_deleted") and hasattr(obj, "deleted_at")


def _is_set_null_on_delete(on_delete):
    """
    on_delete가 SET_NULL 계열인지 판단.
    - SET_NULL, SOFT_DELETE_SET_NULL 직접 사용
    - functools.partial(SET_NULL, ...) 같이 래핑된 경우도 포함
    """
    if (on_delete in (SET_NULL, SOFT_DELETE_SET_NULL) or
        isinstance(on_delete, functools.partial) and on_delete.func in (SET_NULL, SOFT_DELETE_SET_NULL) or
        getattr(on_delete, "__name__", None) == "SET_NULL"):
        return True

    return False


def iter_related_for_soft_delete(obj):
    """
    obj의 reverse 관계(자동 생성된 FK/O2O)를 전부 순회.
    - 기본 정책: soft delete 가능한 모델은 soft cascade
    - 예외: on_delete가 SET_NULL(또는 SOFT_DELETE_SET_NULL)인 경우는 FK를 NULL 처리하고 soft delete는 하지 않음
    - M2M은 제외
    """
    for rel in obj._meta.get_fields():
        if (
            not (rel.is_relation and rel.auto_created and not rel.concrete)
            or isinstance(rel, models.ManyToManyRel)
        ):
            continue

        accessor_name = rel.get_accessor_name()
        if not accessor_name:
            continue

        related_attr = getattr(obj, accessor_name, None)
        if related_attr is None:
            continue

        # reverse relation이 가리키는 "자식 모델의 필드(FK/O2O)"를 얻는다.
        # (ManyToOneRel/OneToOneRel 모두 field 속성으로 원본 필드 접근 가능)
        rel_field = getattr(rel, "field", None)
        if rel_field is None:
            continue

        # reverse O2O
        if getattr(rel, "one_to_one", False):
            try:
                yield ("o2o", related_attr, rel_field)
            except rel.related_model.DoesNotExist:
                continue
            continue

        # reverse FK (many-to-one)
        # RelatedManager라서 all().iterator 가능
        yield ("fk", related_attr, rel_field)


def soft_delete(obj):
    """
    SoftDeleteModel을 soft delete 하면서,
    reverse로 연결된 'soft delete 가능한 모델들'은 전부 soft delete로 연쇄 처리.
    단, on_delete가 SET_NULL(또는 SOFT_DELETE_SET_NULL)인 관계는 자식 soft delete 대신 FK를 NULL 처리.
    """
    if obj is None or getattr(obj, "pk", None) is None:
        return

    now = timezone.now()
    visited = set()
    stack = [obj]

    with transaction.atomic():
        while stack:
            current = stack.pop()
            if current is None or getattr(current, "pk", None) is None:
                continue

            key = (current.__class__, current.pk)
            if key in visited:
                continue
            visited.add(key)

            if not _is_soft_deletable_instance(current):
                continue

            update_fields = []
            if not current.is_deleted:
                current.is_deleted = True
                update_fields.append("is_deleted")
            if current.deleted_at is None:
                current.deleted_at = now
                update_fields.append("deleted_at")

            if update_fields:
                current.save(update_fields=update_fields)

            for rel_kind, related, rel_field in iter_related_for_soft_delete(current):
                on_delete = getattr(getattr(rel_field, "remote_field", None), "on_delete", None)

                # set_null 계열은 자식을 지우지 않고 FK만 NULL 처리
                if _is_set_null_on_delete(on_delete):
                    if rel_kind == "o2o":
                        setattr(related, rel_field.name, None)
                        related.save(update_fields=[rel_field.name])
                        continue

                    # rel_kind == "fk"
                    related.all().update(**{rel_field.name: None})
                    continue

                # 그 외는 soft delete 가능한 모델만 soft cascade
                if rel_kind == "o2o":
                    if _is_soft_deletable_instance(related):
                        stack.append(related)
                    continue

                # rel_kind == "fk"
                for child in related.all().iterator(chunk_size=200):
                    if _is_soft_deletable_instance(child):
                        stack.append(child)


class ModelBase(DjangoBaseModel):
    def __new__(mcs, name, bases, attrs, **kwargs):
        meta = attrs.get("Meta", None)
        if meta is None:
            meta = type("Meta", (), {})
            attrs["Meta"] = meta

        is_softdelete = attrs.get("_soft_delete", False) or any(getattr(b, "_soft_delete", False) for b in bases)
        has_order = attrs.get("_has_order", False) or any(getattr(b, "_has_order", False) for b in bases)

        meta_dict = getattr(meta, "__dict__", {})

        if "ordering" not in meta_dict:
            meta.ordering = ["order", "-created_at"] if has_order else ["-created_at"]

        if "verbose_name" in meta_dict and "verbose_name_plural" not in meta_dict:
            meta.verbose_name_plural = meta.verbose_name

        cls = super().__new__(mcs, name, bases, attrs, **kwargs)

        if is_softdelete:
            new_constraints = []
            changed = False
            for c in cls._meta.constraints:
                if isinstance(c, UniqueConstraint):
                    cond = getattr(c, "condition", None)
                    if cond is None or not _has_is_deleted_false(cond):
                        new_constraints.append(_wrap_softdelete_unique(c))
                        changed = True
                    else:
                        new_constraints.append(c)
                else:
                    new_constraints.append(c)

            if changed:
                cls._meta.constraints = new_constraints

        return cls


class SoftDeleteQuerySet(models.QuerySet):
    def delete(self):
        for obj in self:
            soft_delete(obj)

    def hard_delete(self):
        return super().delete()


class SoftDeleteManagerMixin:
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)

    def filter_with_deleted(self, **kwargs):
        return super().get_queryset().filter(**kwargs)


class SoftDeleteManager(SoftDeleteManagerMixin, models.Manager):
    pass


class SingletonManager(models.Manager):
    """
    singleton model의 객체를 반환하고 없는 경우 None을 반환
    """

    def get(self, *args, **kwargs):
        try:
            return super().get()
        except DoesNotExist:
            return None


class SingletonMixin:
    """
    record를 한개 이상 생성하지 못하도록 하는 모델
    """
    objects = SingletonManager()

    def save(self, *args, **kwargs):
        self.pk = 1  # 저장한 데이터를 덮어씌우는 경우 고정 PK 설정
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise IntegrityError("SingletonModel은 삭제할 수 없습니다.")


class CheckSoftDeleteSetNullMixin:
    def _check_soft_delete_set_null_requires_null(self, **kwargs):
        on_delete = getattr(self.remote_field, "on_delete", None)

        if on_delete is SOFT_DELETE_SET_NULL and not self.null:
            return [
                checks.Error(
                    "SOFT_DELETE_SET_NULL을 on_delete로 쓰면 null=True가 필수입니다.",
                    hint=f"{self.model.__name__}.{self.name}에 null=True를 추가하세요.",
                    obj=self,
                    id="core.E_SDL_001",
                )
            ]
        return []

    def check(self, **kwargs):
        errors = super().check(**kwargs)
        errors.extend(self._check_soft_delete_set_null_requires_null(**kwargs))
        return errors


class CheckVerboseNameAttributeMixin:
    """
    필드에 verbose_name이 정의되어 있는지 체크하는 mixin
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.has_verbose_name = bool(self.verbose_name)

    def _check_verbose_name_attribute(self, **kwargs):
        if not self.has_verbose_name:
            return [checks.Error("필드에 'verbose_name' 속성이 정의되어 있어야 합니다.", obj=self)]
        return []

    def check(self, **kwargs):
        errors = super().check(**kwargs)
        errors.extend(self._check_verbose_name_attribute(**kwargs))
        return errors


class CheckRelatedNameAttributeMixin:
    """
    외래 키 필드에 related_name이 정의되어 있는지 체크하는 mixin
    """

    def _check_related_name_attribute(self, **kwargs):
        if not getattr(self, "_related_name", None):
            return [checks.Error("필드에 'related_name' 속성이 정의되어 있어야 합니다.", obj=self)]
        return []

    def check(self, **kwargs):
        errors = super().check(**kwargs)
        errors.extend(self._check_related_name_attribute(**kwargs))
        return errors


class CharField(CheckVerboseNameAttributeMixin, models.CharField):
    def __init__(self, *args, **kwargs):
        if choices := kwargs.get("choices"):
            kwargs["max_length"] = max(len(choice[0]) for choice in choices)
            # if not kwargs.get("default"):
            #     kwargs["default"] = choices[0][0]

        super().__init__(*args, **kwargs)


# pylint: disable-next=abstract-method
class ForeignKey(CheckSoftDeleteSetNullMixin,
                 CheckVerboseNameAttributeMixin,
                 CheckRelatedNameAttributeMixin,
                 models.ForeignKey):
    pass


# pylint: disable-next=abstract-method
class ManyToManyField(CheckVerboseNameAttributeMixin, CheckRelatedNameAttributeMixin, models.ManyToManyField):
    count = int  # resolve pylint-django's no member error
    all = QuerySet  # resolve pylint-django's no member error
    filter = QuerySet  # resolve pylint-django's no member error


# pylint: disable-next=abstract-method
class OneToOneField(CheckVerboseNameAttributeMixin, models.OneToOneField):
    pass


class FieldFile(models.fields.files.FieldFile):
    """
    protected 옵션 여부에 따라 그에 맞는 path를 반환
    """

    @property
    def url(self):
        if not self:
            return ""

        if not self.field.protected:
            return super().url

        model_ = self.instance.__class__.__name__.lower()
        field = self.field.name
        return f"{settings.PROTECTED_URL_PREFIX}{model_}/{field}/{self.instance.pk}"

    @property
    def size(self):
        try:
            return super().size if self else 0
        except:
            return 0

    @property
    def filename(self):
        return os.path.basename(self.name) if self.name else ""


class FileField(CheckVerboseNameAttributeMixin, models.FileField):
    """
    기존 FileField에서 확장자, 용량 관련 옵션 추가
    Kwargs:
        allowed_content_types (list, optional) - list containing allowed content_types.
          Example:
           - ["image", "document"]
        allowed_extensions (list, optional) - list containing allowed extensions.
          Example:
           - ["pdf", "png", "jpg", "jpeg"]

        max_upload_size (int or str, optional) - a number indicating the maximum file size allowed for upload.
          Examples:
            - 1024 # 1kb
            - 10 * 1024 # 10kb
            - 10 * 1024 * 1024 # 10mb
            - 1kb
            - 10mb
            - 1g or 10g
    """
    attr_class = FieldFile

    CONTENT_CATEGORY_MAPPING = {
        "image": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".webp", ".svg"],
        "document": [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt"],
        "compressed": [".zip", ".rar", ".7z", ".tar", ".gz"],
    }

    def __init__(self, *args,
                 obfuscated=False,
                 protected=False,
                 max_upload_size=0,
                 allowed_content_categories=None,
                 allowed_extensions=None,
                 **kwargs):
        self.obfuscated = obfuscated
        self.protected = protected

        allowed_content_categories = allowed_content_categories or []
        allowed_extensions = allowed_extensions or []

        for category in allowed_content_categories:
            assert category in self.CONTENT_CATEGORY_MAPPING, \
                f"{category}는 유효하지 않은 콘텐츠 카테고리입니다. {self.CONTENT_CATEGORY_MAPPING.keys()} 중에서 선택해주세요."

        allowed_extensions = {f"{'.' if x.startswith('.') else ''}{x.lower()}" for x in allowed_extensions}

        for category in allowed_content_categories:
            allowed_extensions.update(self.CONTENT_CATEGORY_MAPPING.get(category, []))

        allowed_extensions = list(allowed_extensions)

        super().__init__(*args, **kwargs)

        self.allowed_extensions = [x.replace(".", "").lower() for x in allowed_extensions]

        self.max_upload_size = max_upload_size

        self.validators.extend([
            self._validate_allowed_files,
            self._validate_max_upload_size
        ])

    def _validate_allowed_files(self, data):
        filename = data.name
        __, ext = os.path.splitext(filename)
        ext = ext.lower()[1:]

        if not ext:
            raise ValidationError(_(f"{filename} 파일의 확장자가 존재하지 않습니다."))

        if self.allowed_extensions and ext not in self.allowed_extensions:
            raise ValidationError(_(f"허용되지 않는 확장자입니다. : {ext}"))

    def _validate_max_upload_size(self, data):
        if file_size := getattr(data, "_size", None) is None:
            # 일반 파일인 경우 size 속성 사용
            file_size = getattr(data, "size", 0)

        if self.max_upload_size > 0 and file_size > self.max_upload_size:
            raise ValidationError(_(f"최대 {filesizeformat(self.max_upload_size)} 이하의 파일만 업로드 가능합니다. "
                                    f"현재 파일 크기: {filesizeformat(file_size)}"))

    def generate_filename(self, instance, filename):
        model_name = instance._meta.model_name
        field_name = self.name
        if self.obfuscated:
            _, ext = os.path.splitext(filename)
            filename = f"{id_generator()}{ext}"
        fullpath = f"{model_name}/{field_name}/{filename}"

        return f"protected/{fullpath}" if self.protected else fullpath

    def contribute_to_class(self, cls, name, **kwargs):
        super().contribute_to_class(cls, name, **kwargs)
        self._check_unsupported_options(cls)
        self._check_protected_valid(cls)
        self._check_max_upload_size(cls)

    def _check_max_upload_size(self, model):
        units = {
            "kb": 1024,
            "mb": 1024 * 1024,
            "gb": 1024 * 1024 * 1024,
            "g": 1024 * 1024 * 1024,
        }

        if isinstance(self.max_upload_size, int):
            return

        for unit, value in units.items():
            if not self.max_upload_size.lower().endswith(unit):
                continue

            try:
                self.max_upload_size = int(self.max_upload_size.replace(unit, "")) * value
                return
            except ValueError:
                break
        raise ValueError("올바르지 않은 max_upload_size 값입니다. "
                         "정수나 '3kb', '5mb', '2gb', '2g'와 같은 형식이어야 합니다.")

    def _check_unsupported_options(self, model):
        assert not self.upload_to, "upload_to 옵션은 지원되지 않습니다"

    def _is_decorated_with_sync_to_async(self, func):
        source_lines = inspect.getsourcelines(func)[0]
        result = False

        for line in source_lines:
            line = line.strip()
            if line.startswith("async def "):
                return False

            if line.startswith("@sync_to_async"):
                result = True

            elif line.startswith("def "):
                break

        return result and asyncio.iscoroutinefunction(func)

    def _check_protected_valid(self, model):
        assert isinstance(self.protected, bool), \
            f"{model.__name__}.{self.name} / FileField.protected는 반드시 bool 타입이어야 합니다. 현재 타입: {type(self.protected)}"

        permission_method = getattr(model, f"has_{self.name}_permission", None)
        has_permission_method = bool(permission_method)

        assert not (self.protected and not has_permission_method), \
            f"{model.__name__}.{self.name} protected=True로 설정된 경우 모델에 has_{self.name}_permission 메서드가 필요합니다."

        assert not (not self.protected and has_permission_method), \
            f"{model.__name__}.{self.name} protected=False로 설정된 경우 has_{self.name}_permission 메서드가 있으면 안됩니다."

        assert not has_permission_method or self._is_decorated_with_sync_to_async(permission_method), \
            f"{model.__name__}.{self.name} / has_{self.name}_permission 메서드는 반드시 @sync_to_async로 데코레이트되어야 합니다."

        MODEL_MAPPING[model.__name__.lower()] = model

    def get_prep_value(self, value):
        """
        파일 저장 시 경로가 잘못되는 현상 해결
        """
        if value is None:
            return None

        if isinstance(value, FieldFile):
            return value.name

        return str(value)


class TextField(CheckVerboseNameAttributeMixin, models.TextField):
    pass


class BooleanField(CheckVerboseNameAttributeMixin, models.BooleanField):
    pass


class DateField(CheckVerboseNameAttributeMixin, models.DateField):
    pass


class DateTimeField(CheckVerboseNameAttributeMixin, models.DateTimeField):
    strftime = str  # resolve pylint-django's no member error

    def from_db_value(self, value, expression, connection):
        return timezone.localtime(value) if value else value


class TimeField(CheckVerboseNameAttributeMixin, models.TimeField):
    pass


class DurationField(CheckVerboseNameAttributeMixin, models.DurationField):
    pass


class EmailField(CheckVerboseNameAttributeMixin, models.EmailField):
    pass


class IntegerField(CheckVerboseNameAttributeMixin, models.IntegerField):
    pass


class GenericIPAddressField(CheckVerboseNameAttributeMixin, models.GenericIPAddressField):
    pass


class PositiveIntegerField(CheckVerboseNameAttributeMixin, models.PositiveIntegerField):
    pass


class FloatField(CheckVerboseNameAttributeMixin, models.FloatField):
    pass


class URLField(CheckVerboseNameAttributeMixin, models.URLField):
    pass


class DecimalField(CheckVerboseNameAttributeMixin, models.DecimalField):
    pass


class SlugField(CheckVerboseNameAttributeMixin, models.SlugField):
    pass


class ForceEnsureASCIIJSONEncoder(json.JSONEncoder):
    def __init__(self, **kwargs):
        kwargs["ensure_ascii"] = False
        super().__init__(**kwargs)


class JSONField(CheckVerboseNameAttributeMixin, models.JSONField):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.encoder = ForceEnsureASCIIJSONEncoder


class UUIDField(CheckVerboseNameAttributeMixin, models.UUIDField):
    pass


class HardDeleteModel(models.Model, metaclass=ModelBase):
    id = CharField("고유 ID", primary_key=True, default=id_generator, editable=False, max_length=32)
    created_at = DateTimeField("생성일", null=True, blank=True)
    updated_at = DateTimeField("수정일", null=True, blank=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def __str__(self):
        raise NotImplementedError("`__str__()` 메서드는 반드시 구현되어야 합니다.")

    def save(self, *args, **kwargs):
        if not self.created_at:
            self.created_at = timezone.now()

        self.updated_at = timezone.now()
        super().save(*args, **kwargs)


# pylint: disable=abstract-method
class SoftDeleteModel(HardDeleteModel):
    _soft_delete = True
    is_deleted = BooleanField("삭제 여부", default=False, db_index=True)
    deleted_at = DateTimeField("삭제일", null=True, blank=True)

    objects = SoftDeleteManager.from_queryset(SoftDeleteQuerySet)()

    def delete(self, using=None, keep_parents=False):
        soft_delete(self)

    def hard_delete(self, using=None, keep_parents=False):
        super().delete(using, keep_parents)

    class Meta:
        abstract = True


class OrderModelMixin(models.Model):
    _has_order = True
    order = PositiveIntegerField("순서", default=0, db_index=True)

    class Meta:
        abstract = True
