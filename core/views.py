from collections import Counter
from datetime import datetime

from django.shortcuts import render

from classifier.models import CustomerDataset
from datasets.models import Dataset
from datasets.services import build_baskets
from datasets.views import selected_dataset
from datasets.workspace import mine


def dashboard(request):
    """Counts come from the database, run results from this browser's latest runs."""
    dataset, datasets = selected_dataset(request)
    baskets = build_baskets(dataset.items.values_list("transaction_id", "product")) if dataset else {}
    items = Counter(p for basket in baskets.values() for p in basket)
    sizes = Counter(len(basket) for basket in baskets.values())
    customers = mine(CustomerDataset, request)
    activity = [(d.uploaded_at, f"Uploaded transaction dataset {d.filename}") for d in datasets[:5]]
    activity += [(d.uploaded_at, f"Uploaded classification dataset {d.filename}") for d in customers[:5]]

    runs = {}
    for key, model, text in [("last_basket", Dataset, "Apriori analysis of"),
                             ("last_car", CustomerDataset, "Classification of")]:
        run = request.session.get(key)
        source = mine(model, request).filter(pk=run["id"]).first() if run else None
        if source:  # a deleted dataset's results are never shown
            runs[key] = {**run, "filename": source.filename}
            activity.append((datetime.fromisoformat(run["at"]), f"{text} {source.filename}"))
    basket, car = runs.get("last_basket"), runs.get("last_car")
    top = basket["top"] if basket else []
    bars = sorted(sizes.items())
    return render(request, "core/dashboard.html", {
        "active_section": "dashboard", "page_title": "Dashboard",
        "stats": {"total_transactions": len(baskets),
                  "frequent_itemsets": basket["itemsets"] if basket else 0,
                  "association_rules": basket["rules"] if basket else 0,
                  "average_confidence": basket.get("average") if basket else None},
        "dataset": dataset, "basket": basket, "car": car,
        "dataset_count": datasets.count(), "customer_count": customers.count(),
        "transactions": len(baskets), "products": len(items),
        "latest_customer": customers.first(),
        "activity": sorted(activity, reverse=True)[:6],
        "chart_data": {
            "transaction_distribution": {"labels": [f"{n} items" for n, _ in bars],
                                         "values": [v for _, v in bars]},
            "frequent_items": {"labels": [p for p, _ in items.most_common(5)],
                               "values": [v for _, v in items.most_common(5)]},
            "rule_confidence": {"labels": [r[0] for r in top], "values": [r[1] for r in top]},
            "support_confidence": {"points": [{"x": r[2], "y": r[1], "rule": r[0]} for r in top]},
        },
    })


def section_page(request, section):
    sections = {
        "preprocessing": {
            "title": "Data Preprocessing",
            "description": "Prepare transaction data for reliable market basket analysis.",
            "detail": "Connect a dataset to begin cleaning, validating, and preparing transactions.",
        },
        "rules": {
            "title": "Association Rules",
            "description": "Explore relationships between products in customer baskets.",
            "detail": "Association rules will appear here after an analysis has been run.",
        },
        "reports": {
            "title": "Reports",
            "description": "Review and share the outcomes of your basket analysis.",
            "detail": "Your saved reports will be available here once analysis data is connected.",
        },
        "settings": {
            "title": "Settings",
            "description": "Manage your workspace preferences.",
            "detail": "Workspace settings are not configurable yet.",
        },
    }
    page = sections[section]
    return render(
        request,
        "core/section.html",
        {
            "active_section": section,
            "page_title": page["title"],
            "section_description": page["description"],
            "section_detail": page["detail"],
        },
    )