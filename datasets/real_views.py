from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import redirect

from .real_data import SOURCES, DataError, prepare


def download_real(request, kind):
    if kind not in SOURCES:
        raise Http404
    try:
        path = prepare(kind)
    except DataError as error:
        messages.error(request, str(error))
        return redirect("datasets:index")
    return FileResponse(path.open("rb"), as_attachment=True, filename=path.name)