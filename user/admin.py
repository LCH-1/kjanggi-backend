from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from core.handlers import admin

from user.models import User


class UserAdmin(BaseUserAdmin, admin.ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm

    list_display = ("email", "created_at", "is_active", "is_staff")

    list_display_links = ("email", )
    list_filter = ("is_staff", "is_active", )
    ordering = None

    fieldsets = (
        ("Personal info", {"fields": ("email", "password", "fullname", "nickname", "created_at", )}),
        ("Status", {"fields": ("is_active", )}),
        ("Permissions", {"fields": ("is_staff", )}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": (
                "email", "password1", "password2", "fullname",
                "nickname", "is_active", "is_staff"
            )}
         ),
    )

    search_fields = ("email", "fullname", )

    filter_horizontal = []

    inlines = []


admin.site.register(User, UserAdmin)
