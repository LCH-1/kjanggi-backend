import re
import os
import uuid
import json
import subprocess

from datetime import datetime

from django.db import connection
from django.utils.deconstruct import deconstructible
from django.core.cache import cache


@deconstructible
class FilenameObfuscate:
    """
    filefield에 업로드 되는 파일의 파일명을 무작위로 변경할 때 사용
    """

    def __init__(self, sub_path):
        self.path = sub_path

    def __call__(self, instance, filename):
        _, ext = os.path.splitext(filename)
        new_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{uuid.uuid4().hex}{ext}"
        return os.path.join(self.path, new_filename)


def has_jongseong(kstr):
    """ 한글 종성 여부를 판단 """
    kstr = kstr.split(" ")[-1]
    match = re.search("[가-힣]+", str(kstr))

    if match:
        last_char = match.group()[-1]
        return (ord(last_char) - ord("가")) % 28 > 0

    return False


def ul(kstr):
    """ 을/를 조사 반환 """
    return "을" if has_jongseong(kstr) else "를"


def yi(kstr):
    """ 이/가 조사 반환 """
    return "이" if has_jongseong(kstr) else "가"


def en(kstr):
    """ 은/는 조사 반환 """
    return "은" if has_jongseong(kstr) else "는"


def wa(kstr):
    """ 과/와 조사 반환 """
    return "과" if has_jongseong(kstr) else "와"


def get_select_related_fields(model):
    meta = model._meta

    # fk, one to one 정참조
    direct_choices = [f.name for f in meta.fields if f.is_relation]

    # one to one 역참조
    reverse_choices = [f.field.related_query_name() for f in meta.related_objects if f.field.unique]

    return direct_choices + reverse_choices


def get_prefetch_related_fields(model):
    meta = model._meta

    # many to many 제외 역참조
    reverse_choices = [x.field.related_query_name() for x in meta.related_objects if not x.many_to_many and not x.one_to_one]

    # many to many
    manytomany_choices = [x.name for x in meta.many_to_many]

    return reverse_choices + manytomany_choices


def get_cached_list(view_info):
    """
    특정 view의 캐싱 목록 확인
    """
    cached_list_key = f"cached_{view_info}_list"
    cached_list = cache.get(cached_list_key, "[]")
    return cached_list_key, json.loads(cached_list)


def clear_cached_view(view_info):
    """
    특정 view의 캐싱 데이터 삭제
    """
    cached_list_key, cached_list = get_cached_list(view_info)
    cache.delete_many(cached_list)
    cache.delete(cached_list_key)


def clear_all_cache():
    """
    모든 캐싱 데이터 삭제
    """
    cache.clear()


def get_client_ip(request):
    """
    사용자 ip 주소 반환
    """
    if x_forwarded_for := request.META.get("HTTP_X_FORWARDED_FOR"):
        ip = x_forwarded_for.split(",")[0]
    else:
        ip = request.META.get("REMOTE_ADDR")

    return ip


def bash_command(command):
    return subprocess.check_output(command.split(" ")).decode("utf-8").strip()


def clean_db(model):
    model.objects.all().delete()

    with connection.cursor() as cursor:
        table_name = model._meta.db_table
        if connection.vendor == 'sqlite':
            cursor.execute(f"DELETE FROM sqlite_sequence WHERE name='{table_name}'")
        else:
            cursor.execute(f"TRUNCATE TABLE {table_name} RESTART IDENTITY CASCADE")
