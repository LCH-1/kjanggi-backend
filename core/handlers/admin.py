import html


from django import VERSION
from django.contrib.admin.utils import flatten_fieldsets, unquote
from django.urls import reverse
from django.conf import settings
from django.utils.html import format_html
from django.db import models

from unfold.admin import ModelAdmin as UnfoldModelAdmin
from unfold.admin import TabularInline as UnfoldTabularInline
from unfold.admin import StackedInline as UnfoldStackedInline
from unfold.sites import UnfoldAdminSite
from unfold.forms import ActionForm

from core.lib.utils import get_client_ip
from core.handlers.forms import AuthenticationForm
from core.db.models import OrderModelMixin


class LogMixin(UnfoldModelAdmin):
    """
    Model에 추가 및 수정 로그 기록을 남기는 Mixin
    """

    def __init__(self, model, admin_site):
        self.origin_obj = None
        super().__init__(model, admin_site)

    def save_model(self, request, obj, form, change):
        if change:
            self.origin_obj = obj.__class__.objects.get(pk=obj.pk)
        super().save_model(request, obj, form, change)

    def log_addition(self, request, obj, message):
        message = "\n".join([f"{field.name}: {getattr(obj, field.name)}" for field in obj._meta.fields])
        return super().log_addition(request, obj, message)

    def log_change(self, request, obj, message):
        if not self.origin_obj:
            return super().log_change(request, obj, message)

        changes = [f"ip: {get_client_ip(request)}"]
        changes += [f"{field.name}: {getattr(self.origin_obj, field.name)} -> {getattr(obj, field.name)}"
                    for field in obj._meta.fields if getattr(self.origin_obj, field.name) != getattr(obj, field.name)]

        return super().log_change(request, obj, "\n".join(changes))


def readonly_pre_wrap(contents):
    return format_html("<pre class=\"admin-readonly-pre\">{}</pre>", contents)


def readonly_pre_wrap_list(contents):
    value = html.unescape(contents).replace(", ", "\n")
    if not value.strip():
        value = "-"
    return format_html("<pre class=\"admin-readonly-pre admin-readonly-pre--m2m\">{}</pre>", value)


major, minor = VERSION[:2]


class DisableAddPermissionMixin:
    def has_add_permission(self, request, obj=None):
        return False


class DisableChangePermissionMixin:
    def has_change_permission(self, request, obj=None):
        return False


class DisableDeletePermissionMixin:
    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyMixin(DisableAddPermissionMixin,
                    DisableChangePermissionMixin,
                    DisableDeletePermissionMixin):
    """
    Admin에서 모델을 읽기 전용으로 만드는 Mixin
    """


class ReadOnlyInlineMixin(ReadOnlyMixin):
    """
    Inline 모델을 읽기 전용으로 만드는 Mixin
    """
    can_delete = False
    _readonly_fields = []

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        self._readonly_fields = fields
        return fields

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = super().get_readonly_fields(request, obj)
        return set(readonly_fields) | set(self._readonly_fields)


class OrderBaseMixin:
    ordering_field = "order"
    hide_ordering_field = True

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        if "order" in fields:
            fields.remove("order")

        return fields

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = super().get_readonly_fields(request, obj)

        while "order" in readonly_fields:
            readonly_fields.remove("order")

        return readonly_fields


class OrderAdminMixin(OrderBaseMixin):
    def get_list_display_links(self, request, list_display):
        list_display_links = list(super().get_list_display_links(request, list_display))

        if "order" in list_display_links:
            list_display_links.remove("order")

        return list_display_links


class OrderInlineMixin(OrderBaseMixin):
    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        fields.append("order")
        return fields


class AdminMixin:
    """
    Admin에 공통적으로 사용되는 Mixin
    """
    disable_auto_readonly_fields = False
    disable_ordering_fields = False
    disable_setup_fields = False
    _fields = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._fields = []
        self.form_fields = []
        self.added_fields = []
        self.readonly_preprocess_fields = dict(getattr(self, "readonly_preprocess_fields", {}))
        for field in self.model._meta.fields:
            if isinstance(field, models.TextField):
                self.readonly_preprocess_fields.setdefault(field.name, readonly_pre_wrap)
        for field in self.model._meta.many_to_many:
            self.readonly_preprocess_fields.setdefault(field.name, readonly_pre_wrap_list)

    def _get_related_link(self, obj, str_field=None, verbose=None):
        """
        admin 페이지에서 보여지는 field에 fk, m2m, o2o 관계를 가진 model의 링크를 생성
        """
        app_label = obj._meta.app_label
        model_name = obj._meta.model_name
        verbose = verbose or getattr(obj, str_field, "-") if str_field else str(obj)
        link = reverse(f"admin:{app_label}_{model_name}_change", args=[obj.pk])
        return format_html(f'<a href="{link}">{verbose}</a>')

    def _wrap_inline_with_order_mixin(self, inline):
        model = getattr(inline, "model", None)
        if model is None:
            return inline

        if not issubclass(model, OrderModelMixin) or issubclass(inline, OrderInlineMixin):
            return inline

        return type(f"{inline.__name__}WithOrder", (OrderInlineMixin, inline), {})

    def get_inlines(self, request, obj):
        """
        데이터 생성 시 readonly로 지정된 mixin을 작성할 수 없도록 함
        """
        inlines = list(super().get_inlines(request, obj))

        if not obj:
            inlines = [x for x in inlines if not issubclass(x, ReadOnlyInlineMixin)]

        return [self._wrap_inline_with_order_mixin(x) for x in inlines]

    def get_fields(self, request, obj=None):
        """
        admin 페이지에서 보여지는 field의 순서를 models.py에 정의된 순서대로 변경
        """
        EXCLUDE_FIELDS = ["deleted_at", "is_deleted", "updated_at"]

        fields = super().get_fields(request, obj)
        fields = [x for x in fields if x not in EXCLUDE_FIELDS]

        if self.form_fields:
            return self.form_fields

        if not self.fields and not self.disable_ordering_fields:
            ordered_fields = [x.name for x in self.model._meta.fields if x.name in fields]
            result = ordered_fields + [x for x in fields if x not in ordered_fields]
            if "created_at" in result:
                result.remove("created_at")
                result.append("created_at")
            return result
        return fields

    def get_form(self, request, obj=None, change=False, **kwargs):
        if self.fields:
            all_fields = flatten_fieldsets(self.get_fieldsets(request, obj))
            model_fields = [x.name for x in self.model._meta.fields]
            self.added_fields = list(set(all_fields) - set(model_fields))

        return super().get_form(request, obj, change, **kwargs)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        """
        get_readonly_fields에서 사용될 _fields 저장
        """
        obj = self.get_object(request, unquote(object_id))
        self._fields = flatten_fieldsets(self.get_fieldsets(request, obj))

        try:
            self.form_fields = list(self.form(request).fields)
        except AttributeError:
            pass

        return self.changeform_view(request, object_id, form_url, extra_context)

    def get_readonly_fields(self, request, obj=None):
        """
        ModelAdmin에서 model field에 존재하지 않는 field를 추가해서 사용할 경우
        자동으로 read_only_fields하여 에러가 발생하는 것을 방지
        """
        readonly_fields = list(super().get_readonly_fields(request, obj)) + ["created_at"]

        if not obj:
            readonly_fields += self.added_fields
            return readonly_fields

        if not self.disable_auto_readonly_fields:
            model_fields = self.model._meta.fields
            model_mtm_fields = self.model._meta.many_to_many
            model_field_names = [field.name for field in model_fields]
            model_field_names += [field.name for field in model_mtm_fields]

            if self.form_fields:
                form_fields = set(self.form_fields) - set(model_field_names)
            else:
                form_fields = set()

            auto_readonly_fields = [obj._meta.pk.name]
            auto_readonly_fields += [field.name for field in model_fields if not getattr(field, "editable", True)]
            auto_readonly_fields += [
                field for field in self._fields
                if field not in model_field_names + auto_readonly_fields and field not in form_fields
            ]

            readonly_fields += auto_readonly_fields

        return readonly_fields


class InlineMixin:
    def get_formset(self, request, obj=None, **kwargs):
        if self.fields:
            self._fields = self.fields
        return super().get_formset(request, obj, **kwargs)


class ModelAdmin(AdminMixin, UnfoldModelAdmin):
    list_filter_submit = False
    list_filter_sheet = False

    class Media:
        css = {
            "all": ("admin/css/custom.css",)
        }
        js = ("admin/js/filefield_image_preview.js",)


class ExcludeCreateAtMixin:
    def get_fields(self, request, obj=None):
        return [x for x in super().get_fields(request, obj) if x != "created_at"]


class TabularInline(ExcludeCreateAtMixin, AdminMixin, UnfoldTabularInline):
    # MEMO 필요 시 get_readonly_fields에서 parent class로 분기
    disable_auto_readonly_fields = True

    class Media:
        css = {
            "all": ("admin/css/custom.css",)
        }
        js = ("admin/js/filefield_image_preview.js",)


class StackedInline(ExcludeCreateAtMixin, AdminMixin, UnfoldStackedInline):
    disable_auto_readonly_fields = True

    class Media:
        css = {
            "all": ("admin/css/custom.css",)
        }
        js = ("admin/js/filefield_image_preview.js",)


class SingletonModelAdmin(ModelAdmin):
    """
    하나의 record만 생성할 수 있도록 제한하는 Mixin
    """

    def has_add_permission(self, request):
        return not self.model.objects.exists()


class AdminSite(UnfoldAdminSite):
    """
    Admin 페이지에서 보여지는 model 순서를 변경하는 Site
    """
    login_form = AuthenticationForm if settings.USE_OTP else None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._registry_order = []

    def register(self, model_or_iterable, admin_class=ModelAdmin, **options):
        if isinstance(model_or_iterable, (list, tuple, set)):
            for model in model_or_iterable:
                self.register(model, admin_class=admin_class, **options)
            return

        model = model_or_iterable
        resolved_admin_class = admin_class
        if issubclass(model, OrderModelMixin) and not issubclass(admin_class, OrderAdminMixin):
            resolved_admin_class = type(f"{admin_class.__name__}WithOrder", (OrderAdminMixin, admin_class), {})

        super().register(model, resolved_admin_class, **options)
        self._registry_order.append(model)

    def get_app_list(self, request, app_label=None):
        app_dict = self._build_app_dict(request)
        app_list = list(app_dict.values())
        for app in app_list:
            app["models"].sort(key=lambda x: self._registry_order.index(x["model"]))
        return app_list


site = AdminSite()
