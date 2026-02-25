import inspect
from urllib.parse import unquote

from django.http import Http404, JsonResponse
from django.utils.translation import gettext_lazy as _

from rest_framework import status

from core.db import models

from fileserver.utils import sendfile

PERMISSION_DENIED_RESPONSE = JsonResponse(
    {"error": _("파일이 존재하지 않거나 권한이 없습니다.")},
    status=status.HTTP_403_FORBIDDEN
)


async def sendfile_view(request, filename):
    filename = unquote(filename)
    filename = filename.replace("\\", "/").rstrip("/")
    if not filename:
        raise Http404(_("파일이 존재하지 않습니다."))

    return await sendfile(request, filename)


async def protected_sendfile_view(request, model_, field, pk):
    try:
        model = models.MODEL_MAPPING[model_]
        obj = await model.objects.aget(pk=pk)
    except models.DoesNotExist:
        return PERMISSION_DENIED_RESPONSE

    permission_checker = getattr(obj, f"has_{field}_permission", None)

    if not permission_checker or not await permission_checker(request):
        return PERMISSION_DENIED_RESPONSE

    file_ = getattr(obj, field)

    return await sendfile(request, file_.path)
