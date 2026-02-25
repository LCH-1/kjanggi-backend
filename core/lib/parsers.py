from django.http import QueryDict
from rest_framework.parsers import JSONParser, FormParser, MultiPartParser


class RemoveEmptyValueMixin:
    """
    Json, Form parser의 empty value 제거 mixin
    """

    def parse(self, stream, media_type=None, parser_context=None):
        data_ = super().parse(stream, media_type=media_type, parser_context=parser_context)
        if isinstance(data_, dict):
            data = {k: v for k, v in data_.items() if v != "" and v is not None}

        else:
            data = data_

        return data


class RemoveEmptyValueJSONParser(RemoveEmptyValueMixin, JSONParser):
    pass


class RemoveEmptyValueFormParser(RemoveEmptyValueMixin, FormParser):
    pass


class RemoveEmptyValueMultiPartParser(MultiPartParser):
    """
    MultiPartParser의 empty value 제거
    """

    def _process_data(self, data_):
        if isinstance(data_, list):
            return [self._process_data(item) for item in data_]

        if hasattr(data_, 'data') and hasattr(data_, 'files'):
            if isinstance(data_.data, QueryDict):
                processed_data = QueryDict(mutable=True)
                for key, value_list in data_.data.lists():
                    filtered_values = [v for v in value_list if v != "" and v is not None]
                    if filtered_values:
                        processed_data.setlist(key, filtered_values)
                processed_data._mutable = False
            else:
                processed_data = {k: v for k, v in data_.data.items() if v != "" and v is not None}
            return type(data_)(processed_data, data_.files)

        if isinstance(data_, dict):
            return {k: v for k, v in data_.items() if v != "" and v is not None}

        return data_

    def parse(self, stream, media_type=None, parser_context=None):
        data = super().parse(stream, media_type, parser_context)

        return self._process_data(data)
