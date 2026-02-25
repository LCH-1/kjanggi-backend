from django.urls import re_path

from fileserver import views

urlpatterns = [
    re_path(r"^protected/(?P<model_>\w+)/(?P<field>\w+)/(?P<pk>\w+)/?$", views.protected_sendfile_view),
    re_path(r"^(?!protected/)(?P<filename>[ㄱ-ㅎ가-힣()\?& !%\w\s.,/-]+)$", views.sendfile_view),
]
