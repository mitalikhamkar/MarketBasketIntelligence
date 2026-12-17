"""CSV validation, cleaning and basket preparation (no web code here)."""
import csv
import io

import pandas as pd

MAX_BYTES = 5 * 1024 * 1024
MISSING = {"", "nan", "null", "none", "n/a"}


class DatasetError(Exception):
    """The whole file is rejected."""


def _clean(value):
    value = " ".join((value or "").split())  # trim and collapse spaces
    return "" if value.casefold() in MISSING else value


def _note(message, lines):
    shown = ", ".join(map(str, lines[:10])) + (" ..." if len(lines) > 10 else "")
    return f"{message}: {len(lines)} row(s), at CSV line(s) {shown}."


def parse_csv(upload):
    if not upload.name.lower().endswith(".csv"):
        raise DatasetError("Only .csv files are accepted.")
    if upload.size > MAX_BYTES:
        raise DatasetError("The file is larger than 5 MB.")
    try:
        text = upload.read().decode("utf-8-sig")
        if "\0" in text:
            raise DatasetError("This is not a text CSV file.")
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        rows = [(reader.line_num, row) for row in reader]
    except UnicodeDecodeError:
        raise DatasetError("Save the file as 'CSV UTF-8' and upload again.")
    except csv.Error as error:
        raise DatasetError(f"The CSV is malformed: {error}.")
    if not rows:
        raise DatasetError("The file is empty.")

    header = [name.strip().casefold() for name in rows[0][1]]
    plain = [name.replace("_", "").replace(" ", "") for name in header]

    def column(label, names):
        found = [i for i, name in enumerate(plain) if name == names[0]]  # exact format wins
        found = found or [i for i, name in enumerate(plain) if name in names]
        if len(found) != 1:
            raise DatasetError(f"Need exactly one {label} column. Accepted names: "
                               f"{', '.join(names)}. Your columns: {', '.join(header)}.")
        return found[0]

    t_col = column("transaction ID", ["transactionid", "invoiceno", "invoice", "tid", "orderid"])
    p_col = column("product", ["product", "description", "item", "productname", "itemname"])

    items, seen, spelling = [], set(), {}
    bad_shape, no_id, no_product, duplicates, merged = [], [], [], [], []
    for line, row in rows[1:]:
        if row and len(row) != len(header):
            bad_shape.append(line)
            continue
        tid = _clean(row[t_col]) if row else ""
        product = _clean(row[p_col]) if row else ""
        if not tid:
            no_id.append(line)
        if not product:
            no_product.append(line)
        if not tid or not product:
            continue
        if len(tid) > 100 or len(product) > 200:
            bad_shape.append(line)
            continue
        name = spelling.setdefault(product.casefold(), product)
        if name != product:
            merged.append(line)
        if (tid, name) in seen:
            duplicates.append(line)
            continue
        seen.add((tid, name))
        items.append((tid, name))

    if not items:
        raise DatasetError("No valid transaction rows were found.")

    warnings = []
    if len(header) > 2:
        warnings.append("Extra columns were ignored and not stored.")
    for lines, message in [
        (bad_shape, "Excluded, wrong number of columns or value too long"),
        (no_id, "Excluded, empty or missing Transaction_ID"),
        (no_product, "Excluded, empty or missing Product"),
        (duplicates, "Excluded, duplicate transaction-product pair (first copy kept)"),
        (merged, "Kept, product spelling unified ignoring upper/lower case"),
    ]:
        if lines:
            warnings.append(_note(message, lines))
    baskets = build_baskets(items)
    singles = sum(len(b) == 1 for b in baskets.values())
    if singles:
        warnings.append(f"{singles} transaction(s) contain only one product (kept).")
    return {"items": items, "total_rows": len(rows) - 1, "warnings": warnings}


def build_baskets(items):
    """[(T001, Milk), (T001, Bread)] becomes {T001: [Milk, Bread]}."""
    baskets = {}
    for tid, product in items:
        baskets.setdefault(tid, []).append(product)
    return baskets


def one_hot(baskets):
    """True/False table (transaction x product): the input Apriori needs."""
    pairs = pd.DataFrame(
        [(t, p) for t, products in baskets.items() for p in products],
        columns=["Transaction_ID", "Product"])
    table = pd.crosstab(pairs["Transaction_ID"], pairs["Product"]) > 0
    return table.reindex(list(baskets))