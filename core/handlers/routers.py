from rest_framework.routers import Route, DynamicRoute
from rest_framework.routers import DefaultRouter as BaseDefaultRouter


class DefaultRouter(BaseDefaultRouter):
    include_root_view = False

    routes = [
        Route(
            url=r'^{prefix}{trailing_slash}$',
            mapping={
                'get': 'list',
                'post': 'create'
            },
            name='{basename}-list',
            detail=False,
            initkwargs={'suffix': 'List'}
        ),
        DynamicRoute(
            url=r'^{prefix}/{url_path}{trailing_slash}$',
            name='{basename}-{url_name}',
            detail=False,
            initkwargs={}
        ),
        Route(
            url=r'^{prefix}/{lookup}{trailing_slash}$',
            mapping={
                'get': 'retrieve',
                'put': 'update',
                'delete': 'destroy'
            },
            name='{basename}-detail',
            detail=True,
            initkwargs={'suffix': 'Instance'}
        ),
        DynamicRoute(
            url=r'^{prefix}/{lookup}/{url_path}{trailing_slash}$',
            name='{basename}-{url_name}',
            detail=True,
            initkwargs={}
        ),
        Route(
            url=r"^{prefix}/bulk{trailing_slash}$",
            mapping={
                "get": "bulk_retrieve",
                "patch": "bulk_update",
                "delete": "bulk_destroy",
            },
            name="{basename}-bulk",
            detail=False,
            initkwargs={"suffix": "Bulk"}
        ),
    ]


class UserRouter(DefaultRouter):
    """
    UserViewSet을 위한 router
    사용자 정보(retrieve) 조회 시 request.user를 사용, pk 불필요
    """
    routes = [
        Route(
            url=r"^{prefix}{trailing_slash}$",
            mapping={
                "get": "retrieve",
                "post": "create",
                "put": "update",
                "delete": "destroy"
            },
            name="{basename}-api",
            detail=False,
            initkwargs={}
        ),
        DynamicRoute(
            url=r"^{prefix}/{url_path}{trailing_slash}$",
            name="{basename}-{url_name}",
            detail=False,
            initkwargs={}
        ),
        DynamicRoute(
            url=r"^{prefix}/{lookup}/{url_path}{trailing_slash}$",
            name="{basename}-{url_name}",
            detail=True,
            initkwargs={}
        ),
    ]


class CustomActionUrlRouter(DefaultRouter):
    """
    action(detail=True)로 설정 시 url 구조 변경
    기본 url 구조
        - ${pk}/${action_url}/
    수정된 url 구조
        - ${action_url}/${pk(optional)}/
    """
    routes = [
        Route(
            url=r"^{prefix}{trailing_slash}$",
            mapping={
                "get": "list",
                "post": "create",
            },
            name="{basename}-list",
            detail=False,
            initkwargs={"suffix": "List"}
        ),
        DynamicRoute(
            url=r"^{prefix}/{url_path}{trailing_slash}$",
            name="{basename}-{url_name}",
            detail=False,
            initkwargs={}
        ),
        Route(
            url=r"^{prefix}/{lookup}{trailing_slash}$",
            mapping={
                "get": "retrieve",
                "put": "update",
                "delete": "destroy"
            },
            name="{basename}-detail",
            detail=True,
            initkwargs={"suffix": "Instance"}
        ),

        DynamicRoute(
            url=r"^{prefix}/{url_path}/{lookup}{trailing_slash}$",
            name="{basename}-{url_name}",
            detail=True,
            initkwargs={}
        ),
    ]
