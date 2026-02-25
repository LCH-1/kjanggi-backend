import re

from django.conf.urls.static import static
from django.conf import settings
from django.urls import path, include, re_path

from drf_spectacular.views import SpectacularSwaggerView, SpectacularRedocView, SpectacularAPIView
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.handlers import views, admin

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/user/", include("user.urls")),
    path("api/content/", include("content.urls")),
    path("api/fileserver/", include("fileserver.urls")),
    path("api/ckeditor5/", include("django_ckeditor_5.urls")),
]

if settings.SENTRY_DSN:
    urlpatterns += [
        path("api/health/", views.health),
    ]

if settings.DEBUG:
    urlpatterns += [
        re_path(rf"^{re.escape(settings.STATIC_URL.lstrip('/'))}(?P<path>.*)$", views.static_serve),
        path("api/schema/", extend_schema_view(get=extend_schema(exclude=True))(SpectacularAPIView.as_view()), name="schema"),
        path("api/swagger/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
        path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    ]

else:
    urlpatterns += static(settings.STATIC_URL, view=views.static_view, document_root=settings.STATIC_ROOT)
