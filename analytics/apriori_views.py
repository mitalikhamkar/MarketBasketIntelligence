from django.shortcuts import render
from django.utils import timezone

from datasets.services import build_baskets
from datasets.views import selected_dataset

from .apriori import association_rules, parse_percent, run_apriori


def association(request):
    """Results are calculated on every run from the selected dataset, so never stale."""
    dataset, datasets = selected_dataset(request)
    values = {"support": request.GET.get("support", "10"),
              "compare": request.GET.get("compare", "20"),
              "confidence": request.GET.get("confidence", "60")}
    context = {"active_section": "rules", "page_title": "Association Analysis",
               "dataset": dataset, "datasets": datasets, **values}
    if dataset:
        items = dataset.items.values_list("transaction_id", "product")
        baskets = list(build_baskets(items).values())
        context.update(total=len(baskets),
                       product_count=len({p for b in baskets for p in b}))
        if "run" in request.GET:
            try:
                support = parse_percent(values["support"], "Minimum support")
                compare = parse_percent(values["compare"], "Comparison support")
                confidence = parse_percent(values["confidence"], "Minimum confidence")
                if support == compare:
                    raise ValueError("Choose two different support values.")
                result = run_apriori(baskets, support)
                other = run_apriori(baskets, compare)
            except ValueError as error:
                context["error"] = str(error)
            else:
                rules = association_rules(result, confidence)
                request.session[f"tx_{dataset.pk}"] = {
                    "support": str(support), "compare": str(compare),
                    "confidence": str(confidence)}
                average = None
                if rules:
                    average = round(sum(r["confidence"] for r in rules) / len(rules), 2)
                request.session["last_basket"] = {
                    "id": dataset.pk, "at": timezone.now().isoformat(),
                    "support": str(support), "confidence": str(confidence),
                    "itemsets": len(result["frequent"]),
                    "average": average,
                    "rules": len(rules),
                    "top": [[", ".join(r["left"]) + " -> " + ", ".join(r["right"]),
                             round(r["confidence"], 2), round(r["support"], 2)]
                            for r in rules[:200]]}
                context.update(result=result, rules=rules[:200], rule_count=len(rules),
                               runs=[result, other])
    return render(request, "analytics/association.html", context)