"""Our own Apriori and rule mining. No web code and no mining library."""
import math
from collections import Counter
from decimal import Decimal, InvalidOperation
from itertools import combinations

CANDIDATE_LIMIT = 20000


def parse_percent(text, name):
    try:
        value = Decimal(str(text).strip())
    except InvalidOperation:
        raise ValueError(f"{name} must be a number.")
    if not value.is_finite() or not 0 < value <= 100:
        raise ValueError(f"{name} must be more than 0 and at most 100.")
    return value


def min_count(percent, total):
    """Smallest whole count that reaches the threshold (Decimal avoids rounding errors)."""
    return max(1, math.ceil(Decimal(str(percent)) * total / 100))


def generate_candidates(previous):
    """Join step, then subset pruning. `previous` holds sorted tuples of one size."""
    previous = sorted(previous)
    known = set(previous)
    kept, pruned = [], []
    for i, a in enumerate(previous):
        for b in previous[i + 1:]:
            if a[:-1] != b[:-1]:  # join only itemsets sharing all but the last item
                break
            candidate = a + b[-1:]
            missing = [s for s in combinations(candidate, len(a)) if s not in known]
            if missing:
                pruned.append((candidate, missing))  # never counted
            else:
                kept.append(candidate)
            if len(kept) + len(pruned) > CANDIDATE_LIMIT:
                raise ValueError("Too many candidates. Increase the minimum support.")
    return kept, pruned


def run_apriori(baskets, support_percent):
    """baskets: a list of product lists, one per transaction."""
    baskets = [set(b) for b in baskets]
    total = len(baskets)
    if not total:
        raise ValueError("There are no transactions to analyse.")
    need = min_count(support_percent, total)

    # Level 1 candidates are all the unique products.
    counts = Counter((item,) for basket in baskets for item in basket)
    candidates, pruned = sorted(counts), []
    levels, frequent, size = [], {}, 1
    while candidates or pruned:
        if size > 1:
            counts = {c: sum(basket.issuperset(c) for basket in baskets) for c in candidates}
        rows = [{"items": c, "count": counts[c], "percent": 100 * counts[c] / total,
                 "frequent": counts[c] >= need} for c in candidates]
        survivors = {r["items"]: r["count"] for r in rows if r["frequent"]}
        frequent.update(survivors)
        levels.append({"size": size, "rows": rows, "pruned": pruned,
                       "generated": len(rows) + len(pruned),
                       "eliminated": len(rows) - len(survivors),
                       "frequent": len(survivors)})
        candidates, pruned = generate_candidates(survivors)
        size += 1
    return {"total": total, "min_count": need, "support": support_percent,
            "levels": levels, "frequent": frequent,
            "generated": sum(x["generated"] for x in levels),
            "pruned": sum(len(x["pruned"]) for x in levels),
            "eliminated": sum(x["eliminated"] for x in levels)}


def association_rules(result, confidence_percent):
    frequent, total, rules = result["frequent"], result["total"], []
    for itemset, count in frequent.items():
        for size in range(1, len(itemset)):  # neither side can be empty
            for left in combinations(itemset, size):
                right = tuple(i for i in itemset if i not in left)
                if count * 100 < Decimal(str(confidence_percent)) * frequent[left]:
                    continue
                # lift compared with 1 using whole numbers only
                sign = count * total - frequent[left] * frequent[right]
                rules.append({
                    "left": left, "right": right, "count": count,
                    "support": 100 * count / total,
                    "confidence": 100 * count / frequent[left],
                    "lift": count * total / (frequent[left] * frequent[right]),
                    "kind": "positive" if sign > 0 else "negative" if sign < 0 else "independent"})
    for r in rules:
        # Redundant: a rule with a shorter If, same Then, is at least as confident.
        redundant = any(o["right"] == r["right"] and set(o["left"]) < set(r["left"])
                        and o["confidence"] >= r["confidence"] for o in rules)
        r["quality"] = ("Redundant" if redundant else
                        "Strong" if r["lift"] >= 1.2 and r["confidence"] >= 70 else "Weak")
    return sorted(rules, key=lambda r: (-r["lift"], -r["confidence"], r["left"], r["right"]))