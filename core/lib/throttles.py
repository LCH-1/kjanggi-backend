from rest_framework.throttling import SimpleRateThrottle


class MethodRateThrottle(SimpleRateThrottle):
    scope = None
    auth_rate = None
    anon_rate = None

    # pylint: disable=super-init-not-called
    def __init__(self):
        self.method = self.scope.upper()

    def get_cache_key(self, request, view):
        if request.method != self.method:
            return None

        if request.user.is_authenticated:
            ident = request.user.pk
        else:
            ident = self.get_ident(request)

        return self.cache_format % {
            "scope": self.scope,
            "ident": ident,
        }

    def allow_request(self, request, view):
        if request.method != self.method:
            return True
        if request.user.is_authenticated:
            self.rate = self.auth_rate
        else:
            self.rate = self.anon_rate

        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)


class GetMethodRateThrottle(MethodRateThrottle):
    """GET 요청에 대한 스로틀링"""
    scope = "get"
    auth_rate = "10/second"
    anon_rate = "5/second"


class PostMethodRateThrottle(MethodRateThrottle):
    """POST 요청에 대한 스로틀링"""
    scope = "post"
    auth_rate = "5/second"
    anon_rate = "1/second"


class PutMethodRateThrottle(MethodRateThrottle):
    """PUT 요청에 대한 스로틀링"""
    scope = "put"
    auth_rate = "5/second"
    anon_rate = "1/second"


class DeleteMethodRateThrottle(MethodRateThrottle):
    """DELETE 요청에 대한 스로틀링"""
    scope = "delete"
    auth_rate = "5/second"
    anon_rate = "1/second"
