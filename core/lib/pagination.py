from functools import lru_cache

from rest_framework import pagination
from rest_framework.response import Response


class PageNumberPagination(pagination.PageNumberPagination):
    """
    pagination 양식 정의
    get_pagination_class 함수를 통해 동적으로 page_size를 설정하여 사용
    """

    def get_paginated_response(self, data):
        return Response({
            "links": {
                "next": self.get_next_link(),
                "previous": self.get_previous_link()
            },
            "count": self.page.paginator.count,
            "page_count": self.page.paginator.num_pages,
            "page_number": self.page.number,
            "page_size": self.page.paginator.per_page,
            "results": data,
        })


@lru_cache
def get_pagination_class(page_size):
    """
    DynamicPageNumberPagination 클래스를 캐싱하여 반환
    page_size에 따라 동적으로 pagination 클래스를 생성
    """

    _page_size = page_size

    class DynamicPageNumberPagination(PageNumberPagination):
        page_size = _page_size

    return DynamicPageNumberPagination
