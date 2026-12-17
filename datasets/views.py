import hashlib

from django.contrib import messages
from django.db import transaction
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Dataset, TransactionItem
from .real_data import cards
from .workspace import mine, store_file
from .services import DatasetError, build_baskets, one_hot, parse_csv


def selected_dataset(request):
    """Choice comes from the URL, else this browser's session, else the newest upload."""
    datasets = mine(Dataset, request)
    chosen = request.GET.get("dataset")
    if chosen:
        if not chosen.isdecimal() or len(chosen) > 12:
            raise Http404("Unknown dataset.")
        dataset = get_object_or_404(datasets, pk=chosen)
    else:
        dataset = (datasets.filter(pk=request.session.get("dataset_id")).first()
                   or datasets.first())
    if dataset:
        request.session["dataset_id"] = dataset.pk
    return dataset, datasets


def _context(request, section, title):
    dataset, datasets = selected_dataset(request)
    context = {"active_section": section, "page_title": title,
               "dataset": dataset, "datasets": datasets}
    if dataset:
        items = list(dataset.items.values_list("transaction_id", "product"))
        context.update(
            items=items, baskets=build_baskets(items),
            product_count=len({product for _, product in items}))
    return context


def dataset_list(request):
    if request.method == "POST":
        upload = request.FILES.get("file")
        try:
            if not upload:
                raise DatasetError("Choose a CSV file first.")
            raw = upload.read()
            upload.seek(0)
            digest = hashlib.sha256(raw).hexdigest()
            duplicate = mine(Dataset, request).filter(content_hash=digest).first()
            result = None if duplicate else parse_csv(upload)
        except DatasetError as error:
            messages.error(request, f"Upload rejected. {error}")
        else:
            if duplicate:  # the same file again: reuse it, add nothing
                request.session["dataset_id"] = duplicate.pk
                messages.info(request, "This file is already uploaded. Reusing the existing dataset.")
                return redirect("datasets:index")
            with transaction.atomic():  # save everything or nothing
                dataset = Dataset.objects.create(
                    filename=upload.name[:255], total_rows=result["total_rows"],
                    warnings=result["warnings"], session_key=request.session.session_key,
                    content_hash=digest)
                TransactionItem.objects.bulk_create(
                    [TransactionItem(dataset=dataset, transaction_id=t, product=p)
                     for t, p in result["items"]], batch_size=1000)
                store_file("tx", dataset, raw)
            request.session["dataset_id"] = dataset.pk
            messages.success(request, "Dataset validated and saved.")
        return redirect("datasets:index")

    context = _context(request, "datasets", "Datasets")
    context["summaries"] = context["datasets"].annotate(
        transactions=Count("items__transaction_id", distinct=True),
        products=Count("items__product", distinct=True))
    context["sample"] = context.get("items", [])
    context["real_cards"] = cards()
    return render(request, "datasets/index.html", context)


def preprocessing(request):
    context = _context(request, "preprocessing", "Data Preprocessing")
    if context["dataset"]:
        preview = context["baskets"]
        table = one_hot(preview)
        context.update(
            preview=preview, item_rows=context["items"],
            columns=list(table.columns),
            matrix=[(tid, [int(v) for v in row]) for tid, row in zip(table.index, table.values)])
    return render(request, "datasets/preprocessing.html", context)


@require_POST
def delete_dataset(request, pk):
    get_object_or_404(mine(Dataset, request), pk=pk).delete()
    messages.success(request, "Dataset deleted.")
    return redirect("datasets:index")