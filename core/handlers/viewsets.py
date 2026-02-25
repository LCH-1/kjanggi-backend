from django.core.exceptions import FieldError
from django.db import transaction
from django.db.models import Q, Case, When, IntegerField

from rest_framework import mixins, viewsets, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.lib.pagination import get_pagination_class


class SearchQuerysetMixin:
    """
    searches를 통해 url query parameter에서 검색에 사용될 키워드와 필드를 지정할 수 있습니다.
    아래 예시의 경우 ?category=main&search=keyword와 같은 요청에 대해
    각각 category, title/contents 필드에 대해 queryset filter를 적용합니다.
    type(optional) : 검색에 사용될 필드에 대해 lookup을 지정할 수 있으며, 지정하지 않을 경우 일치하는 항목을 검색합니다.

    Example:
      searches = {
          "category": {
              "fields": ["category"],
          },
          "search": {
              "fields": ["title", "contents"],
              "type": "icontains",
          },
      }
    """
    searches = {}

    def get_queryset(self):
        queryset = super().get_queryset()

        if not self.searches:
            return queryset

        query_params = self.request.query_params
        filters = Q()

        for param in query_params.keys():
            if not (search_config := self.searches.get(param, {})):
                continue

            values = query_params.getlist(param)
            search_type = search_config.get("type", "")

            for value in values:
                if not (value := value.strip()):
                    continue

                for field in search_config.get("fields", []):
                    lookup = f"{field}__{search_type}" if search_type else field
                    filters |= Q(**{lookup: value})
        try:
            queryset = queryset.filter(filters).distinct()
        except FieldError as e:
            raise ValidationError("잘못된 검색 필드(또는 lookup)입니다.") from e

        return queryset


class DynamicPaginationMixin:
    @property
    def paginator(self):
        if getattr(self, "disable_pagination", False):
            return None

        if not hasattr(self, "_paginator"):
            raw = self.request.query_params.get("page_size")
            page_size = 12
            if raw is not None:
                try:
                    page_size = max(1, min(int(raw), 100))
                except ValueError:
                    page_size = 12
            self._paginator = get_pagination_class(page_size)()
        return self._paginator


class CreateModelMixin(mixins.CreateModelMixin):
    pass


class ListModelMixin(SearchQuerysetMixin,
                     mixins.ListModelMixin):
    pass


class RetrieveModelMixin(mixins.RetrieveModelMixin):
    pass


class UpdateModelMixin(mixins.UpdateModelMixin):
    def update(self, request, *args, **kwargs):
        return super().update(request, partial=True, *args, **kwargs)


class DestroyModelMixin(mixins.DestroyModelMixin):
    pass


class BulkBaseMixin:
    def _dedup_preserve_order(self, items):
        return list(dict.fromkeys(items))

    def _get_queryset_and_pk_field(self):
        queryset = self.get_queryset()
        model = queryset.model
        pk_field = model._meta.pk.name
        return queryset, model, pk_field

    def _parse_pk_list_from_query(self, request):
        return self._dedup_preserve_order(request.query_params.get("ids"))

    def _parse_pk_list_from_body(self, request):
        if not isinstance(request.data, list) or not request.data:
            return None
        return self._dedup_preserve_order(request.data)

    def _order_by_pk_list(self, queryset, pk_list):
        preserved = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(pk_list)], output_field=IntegerField())
        return list(queryset.order_by(preserved))


class BulkRetrieveMixin(BulkBaseMixin):
    def bulk_retrieve(self, request):
        pk_list = self._parse_pk_list_from_query(request)
        if not pk_list:
            return Response({"error": "ids 쿼리 파라미터가 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)

        queryset, _, _ = self._get_queryset_and_pk_field()
        queryset = queryset.filter(pk__in=pk_list)
        objects = self._order_by_pk_list(queryset, pk_list)

        return Response(self.get_serializer(objects, many=True).data)


class BulkUpdateMixin(BulkBaseMixin):
    def bulk_update(self, request):
        if not isinstance(request.data, list) or not request.data:
            return Response({"error": "리스트 형식의 업데이트 데이터가 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)

        queryset, model, pk_field = self._get_queryset_and_pk_field()
        update_instances = []
        update_fields = set()
        errors = []

        for idx, data in enumerate(request.data):
            if not isinstance(data, dict):
                errors.append({"index": idx, "error": "각 항목은 객체여야 합니다."})
                continue

            pk = data.pop("pk", None)
            if pk is None:
                errors.append({"index": idx, "error": f"{pk_field}가 필요합니다."})
                continue

            try:
                instance = queryset.get(pk=pk)
            except queryset.model.DoesNotExist:
                errors.append({"index": idx, "pk": pk, "error": "존재하지 않는 데이터입니다."})
                continue

            serializer = self.get_serializer(instance, data=data, partial=True)
            serializer.is_valid(raise_exception=True)
            validated_data = {k: v for k, v in serializer.validated_data.items() if k in data}

            for k, v in validated_data.items():
                setattr(instance, k, v)
                update_fields.add(k)
            update_instances.append(instance)

        if errors:
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)

        if update_fields and update_instances:
            with transaction.atomic():
                model.objects.bulk_update(update_instances, fields=list(update_fields))

        return Response(self.get_serializer(update_instances, many=True).data)


class BulkDestroyMixin(BulkBaseMixin):
    def bulk_delete(self, request):
        pk_list = self._parse_pk_list_from_body(request)
        if not pk_list:
            return Response({"error": "리스트 형식의 pk 목록이 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)

        queryset, _, _ = self._get_queryset_and_pk_field()
        queryset = queryset.filter(pk__in=pk_list)
        objects = list(queryset)

        if len(objects) != len(pk_list):
            existing_pks = {obj.pk for obj in objects}
            missing = [pk for pk in pk_list if pk not in existing_pks]
            return Response({"error": "존재하지 않는 데이터가 포함되어 있습니다.", "missing": missing}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            for obj in objects:
                obj.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


class GenericViewSet(viewsets.GenericViewSet):
    pass


class ReadOnlyModelViewSet(ListModelMixin,
                           RetrieveModelMixin,
                           GenericViewSet):
    pass


class ModelViewSet(CreateModelMixin,
                   RetrieveModelMixin,
                   UpdateModelMixin,
                   DestroyModelMixin,
                   ListModelMixin,
                   GenericViewSet):
    pass
