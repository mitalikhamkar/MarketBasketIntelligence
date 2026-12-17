"""Temporary per-visitor workspaces. No accounts: a visitor is a Django session.

A dataset belongs to the session that uploaded it. The session cookie lasts 24 hours
after the visitor's last request, and cleanup() removes workspaces whose session is gone.
Rows with an empty session_key are older data from before sessions existed. Nobody sees
them; purge_legacy() removes them when you want a clean database.
"""
import shutil
import time
from pathlib import Path

from django.conf import settings
from django.utils import timezone

RETENTION = 24 * 60 * 60
ROOT = settings.DATA_DIR / "workspace_files"
_last_cleanup = 0.0


def mine(model, request):
    """Datasets this visitor may see. Also renews the 24 hour session."""
    global _last_cleanup
    if not request.session.session_key:
        request.session.create()
    request.session.set_expiry(RETENTION)  # persistent cookie, renewed on every visit
    if time.time() - _last_cleanup > 3600:
        _last_cleanup = time.time()
        try:
            cleanup()
        except Exception:  # cleanup must never break a page
            pass
    return model.objects.filter(session_key=request.session.session_key)


def _path(kind, session_key, digest):
    return Path(ROOT) / session_key / f"{kind}_{digest}.csv"


def store_file(kind, dataset, raw):
    """Keeps the uploaded file temporarily, inside this visitor's folder."""
    path = _path(kind, dataset.session_key, dataset.content_hash)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def remove_file(kind, dataset):
    if dataset.session_key and dataset.content_hash:
        path = _path(kind, dataset.session_key, dataset.content_hash)
        path.unlink(missing_ok=True)
        try:
            path.parent.rmdir()  # only succeeds when the folder is empty
        except OSError:
            pass


def cleanup():
    """Deletes workspaces of expired sessions. Live sessions are never touched."""
    from classifier.models import CustomerDataset
    from django.contrib.sessions.models import Session

    from .models import Dataset

    now = timezone.now()
    live = set(Session.objects.filter(expire_date__gt=now).values_list("session_key", flat=True))
    removed = 0
    for model in (Dataset, CustomerDataset):
        for item in model.objects.exclude(session_key="").exclude(session_key__in=live):
            item.delete()
            removed += 1
    if Path(ROOT).exists():
        for folder in Path(ROOT).iterdir():
            if folder.is_dir() and folder.name not in live:
                shutil.rmtree(folder, ignore_errors=True)
    Session.objects.filter(expire_date__lte=now).delete()
    return removed


def purge_legacy():
    """Deletes data uploaded before sessions existed. Run once before going live."""
    from classifier.models import CustomerDataset

    from .models import Dataset

    removed = 0
    for model in (Dataset, CustomerDataset):
        for item in model.objects.filter(session_key=""):
            item.delete()
            removed += 1
    return removed