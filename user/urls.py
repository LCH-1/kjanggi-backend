from django.urls import path, include

from core.handlers.routers import UserRouter

from user import views


user_router = UserRouter()
user_router.register("", views.UserViewSet, basename="user")

urlpatterns = [
    path("", include(user_router.urls)),
]
