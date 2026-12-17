"""Reports page, CSV and PDF. Everything is recalculated from the chosen dataset."""
import csv
import io
from decimal import Decimal
from xml.sax.saxutils import escape

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils.text import slugify
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, TableStyle

from classifier.car import default_class, evaluate, items, mine, predict, split
from classifier.models import CustomerDataset
from datasets.models import Dataset
from datasets.workspace import mine as owned
from datasets.services import build_baskets

from .apriori import association_rules, run_apriori


def join(values):
    return ", ".join(values)


def pc(value):
    return f"{value:.2f}%"


def basket_sections(dataset, settings):
    """Each section: key -> (title, column headings, rows)."""
    items = list(dataset.items.values_list("transaction_id", "product"))
    baskets = list(build_baskets(items).values())
    runs = [run_apriori(baskets, settings[k]) for k in ("support", "compare")]
    main = runs[0]
    rules = association_rules(main, settings["confidence"])
    summary = [("Dataset", dataset.filename), ("Transactions", main["total"]),
               ("Transaction-item records", len(items)),
               ("Unique products", len({p for _, p in items})),
               ("Minimum support %", settings["support"]),
               ("Comparison support %", settings["compare"]),
               ("Minimum confidence %", settings["confidence"])]
    summary += [("Preprocessing", w) for w in dataset.warnings or ["No cleaning warnings"]]
    frequent = [(len(i), join(i), n, pc(100 * n / main["total"]))
                for i, n in main["frequent"].items()]
    rule_rows = [(join(r["left"]), join(r["right"]), r["count"], pc(r["support"]),
                  pc(r["confidence"]), f'{r["lift"]:.3f}', r["quality"]) for r in rules]
    trace = [(f'{x["support"]}%', lv["size"], join(c), "-", "Pruned (subset " + join(m[0]) + ")")
             for x in runs[:1] for lv in x["levels"] for c, m in lv["pruned"]]
    trace += [(f'{main["support"]}%', lv["size"], join(r["items"]), r["count"],
               "Frequent" if r["frequent"] else "Below support")
              for lv in main["levels"] for r in lv["rows"]]
    findings = [("Frequent itemsets", f"{len(main['frequent'])} at {main['support']}% and "
                 f"{len(runs[1]['frequent'])} at {runs[1]['support']}%")]
    findings += [("Rule to consider", f"{join(r['left'])} -> {join(r['right'])}, confidence "
                  f"{pc(r['confidence'])}, lift {r['lift']:.3f}: test as a bundle or shelf placement")
                 for r in rules if r["quality"] == "Strong"][:3]
    findings.append(("Limitation", "Association does not prove causation. Results describe only "
                                   "this dataset."))
    return {
        "summary": ("Summary and preprocessing", ["Item", "Value"], summary),
        "itemsets": ("Frequent itemsets", ["Level", "Itemset", "Count", "Support"], frequent),
        "rules": ("Association rules", ["If", "Then", "Count", "Support", "Confidence", "Lift",
                                        "Quality"], rule_rows),
        "levels": ("Candidates and support comparison",
                   ["Support %", "Level", "Generated", "Pruned", "Eliminated", "Frequent"],
                   [(x["support"], lv["size"], lv["generated"], len(lv["pruned"]),
                     lv["eliminated"], lv["frequent"]) for x in runs for lv in x["levels"]]),
        "trace": ("Candidate trace", ["Support", "Level", "Candidate", "Count", "Outcome"], trace),
        "meaning": ("Important rules and how to read them", ["Topic", "Meaning"], [
            (f"{join(r['left'])} -> {join(r['right'])} ({r['quality']})",
             f"{pc(r['confidence'])} of baskets with {join(r['left'])} also had {join(r['right'])}. "
             f"Both appear in {pc(r['support'])} of all baskets. Lift {r['lift']:.3f}.")
            for r in [r for r in rules if r["quality"] != "Redundant"][:5]] + [
            ("Support", "How often an itemset appears in all transactions"),
            ("Confidence", "How often the consequent occurs when the antecedent occurs"),
            ("Lift", "Confidence compared with the consequent's overall frequency"),
            ("Label order", "1 Redundant: a simpler rule with the same consequent has at least "
                            "equal confidence. 2 Strong: confidence >= 70% and lift >= 1.2. "
                            "3 Weak: all others.")]),
        "findings": ("Findings and limitations", ["Topic", "Detail"], findings)}


def customer_sections(dataset, settings):
    train, test = split(dataset.records)
    rules, trace, removed = mine(train, Decimal(settings["support"]),
                                 Decimal(settings["confidence"]))
    default = default_class(train)
    summary = [("Dataset", dataset.filename), ("Records", len(dataset.records)),
               ("Attributes", join(dataset.attributes)), ("Training records", len(train)),
               ("Testing records", len(test)), ("Minimum support %", settings["support"]),
               ("Minimum confidence %", settings["confidence"]), ("Default class", default),
               ("Strategy", "Highest-ranked matching rule decides (confidence, support, shorter "
                            "rule, name). No match: default class. 70/30 split, seed 42."),
               ("Redundant rules removed", removed)]
    summary += [("Preprocessing", w) for w in dataset.warnings]
    if test:
        s = evaluate(rules, default, test)
        scores = [("True positives", s["tp"]), ("False negatives", s["fn"]),
                  ("False positives", s["fp"]), ("True negatives", s["tn"]),
                  ("Unmatched test records", s["unmatched"])]
        scores += [(k.upper() if k == "f1" else k.title(), pc(s[k]))
                   for k in ("accuracy", "precision", "recall", "f1")]
    else:
        scores = [("Not available", "Each class needs at least 4 records")]
    candidates = [(lv["size"], join(c), "-", "Pruned") for lv in trace["levels"]
                  for c, _ in lv["pruned"]]
    candidates += [(lv["size"], join(r["items"]), r["count"],
                    "Passed" if r["frequent"] else "Below support")
                   for lv in trace["levels"] for r in lv["rows"]]
    yes = sum(label == "Yes" for _, label in dataset.records)
    total = len(dataset.records)
    summary += [("Class Yes", f"{yes} ({pc(100 * yes / total)})"),
                ("Class No", f"{total - yes} ({pc(100 - 100 * yes / total)})"),
                ("Identifier columns", "Never used for prediction; any ignored ones are listed "
                                       "under Preprocessing")]
    examples = []
    for values, actual in test[:5]:
        guess, matches = predict(rules, default, values)
        reason = (join(matches[0]["items"]) + f" -> {matches[0]['label']} "
                  f"({pc(matches[0]['confidence'])})") if matches else "No match: default class"
        examples.append((join(items(values)), guess, actual, reason))
    return {
        "summary": ("Summary and strategy", ["Item", "Value"], summary),
        "evaluation": ("Evaluation (positive class: Yes)", ["Measure", "Value"], scores),
        "rules": ("Class Association Rules",
                  ["Rank", "Antecedent", "Consequent", "Count", "Support", "Confidence"],
                  [(n, join(r["items"]), r["label"], f'{r["hits"]} of {r["covered"]}',
                    pc(r["support"]), pc(r["confidence"])) for n, r in enumerate(rules, 1)]),
        "levels": ("Candidate generation and pruning",
                   ["Level", "Generated", "Pruned", "Below support", "Passed"],
                   [(lv["size"], lv["generated"], len(lv["pruned"]), lv["eliminated"],
                     lv["frequent"]) for lv in trace["levels"]]),
        "examples": ("Prediction examples from the test records",
                     ["Customer attributes", "Predicted", "Actual", "Matching rule"], examples),
        "trace": ("Candidate trace", ["Level", "Candidate", "Count", "Outcome"], candidates),
        "findings": ("Findings and limitations", ["Topic", "Detail"], [
            ("Conclusion", f"{len(rules)} rules learnt from {len(train)} training records. "
             + (f"Test accuracy was {scores[5][1]}." if test else "Too few records to test.")),
            ("Limitation", "One train/test split. Predictions are not certain and rules do not "
                           "show causation.")])}


KINDS = {"basket": (Dataset, basket_sections, "tx", "Market Basket Analysis"),
         "customer": (CustomerDataset, customer_sections, "car", "Associative Classification")}


def reports(request):
    groups = []
    for kind, (model, _, prefix, title) in KINDS.items():
        rows = [(d, request.session.get(f"{prefix}_{d.pk}")) for d in owned(model, request)]
        groups.append((kind, title, rows))
    return render(request, "analytics/reports.html",
                  {"active_section": "reports", "page_title": "Reports", "groups": groups})


def safe(value):
    """Stops spreadsheet programs from running a cell as a formula."""
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) and text != "-" else text


def download(request, kind, pk, part):
    if kind not in KINDS:
        raise Http404
    model, build, prefix, title = KINDS[kind]
    dataset = get_object_or_404(owned(model, request), pk=pk)
    settings = request.session.get(f"{prefix}_{dataset.pk}")
    if not settings:
        return HttpResponse("Run the analysis for this dataset first.", status=409)
    sections = build(dataset, settings)
    if part != "pdf" and part not in sections:
        raise Http404
    name = f"{kind}_{pk}_{slugify(dataset.filename.rsplit('.', 1)[0])}_{'report' if part == 'pdf' else part}"
    if part == "pdf":
        buffer, styles = io.BytesIO(), getSampleStyleSheet()
        page = landscape(A4)
        story = [Paragraph("Market Basket Intelligence and Associative Classification System",
                           styles["Title"]), Paragraph(title + " Report", styles["Heading1"])]
        for key, (heading, head, rows) in sections.items():
            if key == "trace":  # the full trace is in the CSV
                continue
            story.append(Paragraph(heading, styles["Heading2"]))
            data = [[Paragraph(escape(str(v)), styles["BodyText"]) for v in row]
                    for row in [head, *(rows or [["None"] + [""] * (len(head) - 1)])]]
            table = LongTable(data, colWidths=[(page[0] - 72) / len(head)] * len(head),
                              repeatRows=1)
            table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                                       ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story.append(table)
        SimpleDocTemplate(buffer, pagesize=page, leftMargin=36, rightMargin=36).build(story)
        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        name += ".pdf"
    else:
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response.write("\ufeff")
        _, head, rows = sections[part]
        writer = csv.writer(response)
        writer.writerow(head)
        writer.writerows([safe(v) for v in row] for row in rows)
        name += ".csv"
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response