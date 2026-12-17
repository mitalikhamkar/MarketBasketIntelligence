from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect, render

from analytics.apriori import parse_percent

import hashlib

from datasets.workspace import mine as owned, store_file

from .car import default_class, evaluate, items, mine, parse_customers, predict, split
from .models import CustomerDataset


def classification(request):
    context = {"active_section": "classification", "page_title": "Associative Classification"}
    if request.method == "POST":
        if request.POST.get("delete", "").isdecimal():
            get_object_or_404(owned(CustomerDataset, request), pk=request.POST["delete"]).delete()
            return redirect("classifier:index")
        upload = request.FILES.get("file")
        try:
            if not upload:
                raise ValueError("Choose a CSV file.")
            raw = upload.read()
            upload.seek(0)
            digest = hashlib.sha256(raw).hexdigest()
            duplicate = owned(CustomerDataset, request).filter(content_hash=digest).first()
            data = None if duplicate else parse_customers(upload, request.POST.get("target", ""))
        except ValueError as error:
            context["error"] = str(error)
        else:
            if duplicate:  # the same file again: reuse it, add nothing
                return redirect(f"{request.path}?dataset={duplicate.pk}")
            saved = CustomerDataset.objects.create(
                filename=upload.name[:255], session_key=request.session.session_key,
                content_hash=digest, **data)
            store_file("car", saved, raw)
            return redirect(f"{request.path}?dataset={saved.pk}")

    datasets = owned(CustomerDataset, request)
    chosen = request.GET.get("dataset", "")
    dataset = get_object_or_404(datasets, pk=chosen) if chosen.isdecimal() else datasets.first()
    support = request.GET.get("support", "10")
    confidence = request.GET.get("confidence", "60")
    context.update(datasets=datasets, dataset=dataset, support=support, confidence=confidence)
    if not dataset:
        return render(request, "classifier/classification.html", context)

    records = dataset.records
    fields = [{"name": f"a{i}", "label": name, "chosen": request.GET.get(f"a{i}", ""),
               "options": sorted({v[name] for v, _ in records if name in v})}
              for i, name in enumerate(dataset.attributes)]
    yes = sum(label == "Yes" for _, label in records)
    context.update(fields=fields, total=len(records), yes=yes, no=len(records) - yes,
                   preview=[(", ".join(items(v)), label) for v, label in records[:10]])
    if "run" in request.GET:
        try:
            s = parse_percent(support, "Minimum support")
            c = parse_percent(confidence, "Minimum confidence")
            train, test = split(records)
            rules, trace, removed = mine(train, s, c)
        except ValueError as error:
            context["error"] = str(error)
        else:
            request.session[f"car_{dataset.pk}"] = {"support": str(s), "confidence": str(c)}
            default = default_class(train)
            context.update(ran=True, rules=rules, trace=trace, removed=removed,
                           default=default, train_count=len(train), test_count=len(test),
                           scores=evaluate(rules, default, test) if test else None)
            score = context["scores"]
            request.session["last_car"] = {
                "id": dataset.pk, "at": timezone.now().isoformat(),
                "accuracy": round(score["accuracy"], 2) if score else None}
            customer = {f["label"]: f["chosen"] for f in fields if f["chosen"]}
            if customer:
                label, matches = predict(rules, default, customer)
                context.update(prediction=label, matches=matches[:5],
                               conflict=len({m["label"] for m in matches}) > 1)
    return render(request, "classifier/classification.html", context)