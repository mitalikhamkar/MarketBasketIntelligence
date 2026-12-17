"""Class Association Rules and a rule-based classifier (no mining library).

Support(X -> class) = records having X AND the class / ALL training records.
Confidence(X -> class) = records having X AND the class / records having X.
"""
import csv
import io
import random

from analytics.apriori import min_count, run_apriori

TARGET = "PromotionResponse"


LABEL_NAMES = ("y", "response", "subscribed", "converted", "purchased", "class", "label",
               "target")


def parse_customers(upload, target_name=""):
    if not upload.name.lower().endswith(".csv") or upload.size > 2 * 1024 * 1024:
        raise ValueError("Upload a .csv file of at most 2 MB.")
    try:
        text = upload.read().decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error):
        raise ValueError("The file is not a readable UTF-8 CSV.")
    if len(rows) < 2:
        raise ValueError("The file has no data rows.")
    header = [h.strip() for h in rows[0]]
    low = [h.casefold() for h in header]
    wanted = target_name.strip().casefold()
    if not wanted:
        found = [n for n in low if n in LABEL_NAMES]
        wanted = TARGET.casefold() if TARGET.casefold() in low else (
            found[0] if len(found) == 1 else "")
    if wanted not in low:
        raise ValueError(f"Missing target column. Type its name in the target box. "
                         f"Your columns: {', '.join(header)}.")
    if "" in header or len(set(low)) != len(low):
        raise ValueError("Column names must be filled in and unique.")
    target = low.index(wanted)
    ids = [i for i, h in enumerate(low) if h == "id" or h.endswith(("_id", "customerid"))]
    used = [i for i in range(len(header)) if i != target and i not in ids]
    if not used:
        raise ValueError("No attribute columns found.")

    records, seen_ids, spelling = [], set(), {}
    bad_shape, bad_label, duplicate, missing = [], [], [], []
    for line, row in enumerate(rows[1:], start=2):
        row = [" ".join(v.split()) for v in row]
        if len(row) != len(header):
            bad_shape.append(line)
            continue
        label = {"yes": "Yes", "no": "No"}.get(row[target].casefold())
        if not label:
            bad_label.append(line)
            continue
        key = row[ids[0]] if ids else ""
        if key and key in seen_ids:
            duplicate.append(line)
            continue
        seen_ids.add(key)
        values = {}
        for i in used:
            if row[i].casefold() in {"", "null", "nan", "n/a"}:
                missing.append(line)
            else:
                values[header[i]] = spelling.setdefault((i, row[i].casefold()), row[i])
        records.append([values, label])
    if not records:
        raise ValueError("No rows have a Yes or No target value.")
    for i in used:
        found = {r[0].get(header[i]) for r in records} - {None}
        if len(found) > 10 and all(v.replace(".", "", 1).lstrip("-").isdigit() for v in found):
            raise ValueError(f"{header[i]} looks numeric. Convert it into categories first.")

    warnings = []
    if ids:
        warnings.append("Identifier columns not used for prediction: "
                        + ", ".join(header[i] for i in ids))
    for lines, text in [(bad_shape, "Rows excluded, wrong column count"),
                        (bad_label, "Rows excluded, target missing or not Yes/No"),
                        (duplicate, "Rows excluded, repeated ID (first kept)"),
                        (missing, "Missing values left out of the items, rows kept")]:
        if lines:
            warnings.append(f"{text}: {len(lines)} (CSV lines {', '.join(map(str, lines[:8]))}).")
    return {"attributes": [header[i] for i in used], "records": records, "warnings": warnings}


def items(values):
    return [f"{name}={value}" for name, value in values.items()]


def mine(records, support, confidence):
    """Returns (ranked and pruned rules, Apriori trace, number of rules removed)."""
    baskets = [set(items(values)) for values, _ in records]
    total = len(records)
    # A rule's support can't exceed its antecedent's, so this pruning is safe.
    trace = run_apriori(baskets, support)
    need = min_count(support, total)
    rules = []
    for antecedent, count in trace["frequent"].items():
        for label in ("Yes", "No"):
            hits = sum(b.issuperset(antecedent) and r[1] == label
                       for b, r in zip(baskets, records))
            if hits >= need and hits * 100 >= confidence * count:
                rules.append({"items": antecedent, "label": label, "hits": hits, "covered": count,
                              "support": 100 * hits / total, "confidence": 100 * hits / count})
    # Ranking: confidence, then support, then shorter rule, then alphabetical.
    rules.sort(key=lambda r: (-r["hits"] / r["covered"], -r["hits"], len(r["items"]), r["items"]))
    # Pruning: drop a rule if a higher-ranked, more general rule of the same class exists.
    kept = []
    for rule in rules:
        if not any(k["label"] == rule["label"] and set(k["items"]) < set(rule["items"])
                   for k in kept):
            kept.append(rule)
    return kept, trace, len(rules) - len(kept)


def default_class(records):
    yes = sum(label == "Yes" for _, label in records)
    return "Yes" if yes > len(records) - yes else "No"  # a tie gives No


def predict(rules, default, values):
    """The highest-ranked matching rule decides. Returns (label, matching rules)."""
    have = set(items(values))
    matches = [r for r in rules if have.issuperset(r["items"])]
    return (matches[0]["label"] if matches else default), matches


def split(records, seed=42):
    """Stratified 70/30 split: each class is shuffled and divided separately."""
    rng = random.Random(seed)
    train, test = [], []
    for label in ("Yes", "No"):
        group = [r for r in records if r[1] == label]
        if len(group) < 4:
            return records, []  # too small to evaluate honestly
        rng.shuffle(group)
        cut = round(len(group) * 0.3)
        test += group[:cut]
        train += group[cut:]
    return train, test


def evaluate(rules, default, test):
    tp = fp = fn = tn = unmatched = 0
    for values, actual in test:
        guess, matches = predict(rules, default, values)
        unmatched += not matches
        tp += guess == "Yes" and actual == "Yes"
        fp += guess == "Yes" and actual == "No"
        fn += guess == "No" and actual == "Yes"
        tn += guess == "No" and actual == "No"
    ratio = lambda a, b: a / b if b else 0.0
    precision, recall = ratio(tp, tp + fp), ratio(tp, tp + fn)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "unmatched": unmatched,
            "accuracy": 100 * ratio(tp + tn, len(test)), "precision": 100 * precision,
            "recall": 100 * recall, "f1": 100 * ratio(2 * precision * recall, precision + recall)}