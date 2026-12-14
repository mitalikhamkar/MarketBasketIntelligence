from django.shortcuts import render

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
                context.update(result=result, rules=rules[:200], rule_count=len(rules),
                               runs=[result, other])
    return render(request, "analytics/association.html", context)