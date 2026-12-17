"""Downloads real UCI datasets and converts them to this website's upload formats."""
import csv
import io
import json
import random
import shutil
import tempfile
import urllib.request
import zipfile
from collections import Counter

from django.conf import settings

FOLDER = settings.DATA_DIR / "prepared_data"
BUNDLED = settings.BASE_DIR / "prepared_data"  # files committed with the project, if any
CATEGORIES = ["job", "marital", "education", "default", "housing", "loan",
              "contact", "month", "poutcome"]
SOURCES = {
    "retail": {
        "title": "Online Retail II (Market Basket Analysis)",
        "file": "real_world_market_basket.csv",
        "page": "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
        "zip": "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip",
        "about": "UK-based online retailer invoices. Subset: the 40 most frequent products and "
                 "1,500 randomly chosen invoices (seed 42) containing at least two of them."},
    "bank": {
        "title": "Bank Marketing (Associative Classification)",
        "file": "real_world_classification.csv",
        "page": "https://archive.ics.uci.edu/dataset/222/bank+marketing",
        "zip": "https://archive.ics.uci.edu/static/public/222/bank+marketing.zip",
        "about": "Bank phone campaign records. Subset: 5,000 rows sampled per class (seed 42). "
                 "Duration is excluded."},
}


class DataError(Exception):
    pass


def find_member(data, name):
    """Looks for a file inside a zip, including zips inside the zip."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for member in archive.namelist():
            if member.rsplit("/", 1)[-1].casefold() == name.casefold():
                return archive.read(member)
        for member in archive.namelist():
            if member.lower().endswith(".zip"):
                found = find_member(archive.read(member), name)
                if found:
                    return found
    return None


def retail_rows(workbook_bytes, top=40, limit=1500):
    from openpyxl import load_workbook

    baskets = {}
    book = load_workbook(io.BytesIO(workbook_bytes), read_only=True)
    for sheet in book.worksheets:
        rows = sheet.iter_rows(values_only=True)
        head = [str(h).replace(" ", "").casefold() for h in next(rows)]
        invoice = head.index("invoice" if "invoice" in head else "invoiceno")
        code, text, quantity, price = (head.index(n) for n in (
            "stockcode", "description", "quantity", "price" if "price" in head else "unitprice"))
        for row in rows:
            number = str(row[invoice] or "").strip()
            product = " ".join(str(row[text] or "").split()).upper()
            # Skip blanks, cancellations, returns and non-product codes such as POST or M.
            if (not number or number.upper().startswith("C") or not product
                    or not any(c.isdigit() for c in str(row[code]))
                    or (row[quantity] or 0) <= 0 or (row[price] or 0) <= 0):
                continue
            baskets.setdefault(number, set()).add(product)  # a set removes duplicates
    counts = Counter(p for basket in baskets.values() for p in basket)
    popular = {p for p, _ in counts.most_common(top)}
    chosen = sorted(n for n, basket in baskets.items() if len(basket & popular) >= 2)
    if len(chosen) > limit:
        chosen = sorted(random.Random(42).sample(chosen, limit))
    return ["Transaction_ID", "Product"], [
        [n, p] for n in chosen for p in sorted(baskets[n] & popular)]


def bank_rows(csv_bytes, limit=5000):
    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig")), delimiter=";")
    groups = {"yes": [], "no": []}
    for row in reader:
        if row["y"] in groups:
            values = ["" if row[c] == "unknown" else row[c] for c in CATEGORIES]
            groups[row["y"]].append(values + [row["y"].title()])
    total = len(groups["yes"]) + len(groups["no"])
    rng, rows = random.Random(42), []
    for group in groups.values():
        take = len(group) if total <= limit else round(limit * len(group) / total)
        rows += rng.sample(group, take)
    rng.shuffle(rows)
    return CATEGORIES + ["PromotionResponse"], rows


def where(kind):
    for folder in (FOLDER, BUNDLED):
        if (folder / f"{kind}.json").exists() and (folder / SOURCES[kind]["file"]).exists():
            return folder
    return None


def info(kind):
    folder = where(kind)
    return json.loads((folder / f"{kind}.json").read_text()) if folder else None


def cards():
    return [{"kind": k, "info": info(k), **v} for k, v in SOURCES.items()]


def prepare(kind):
    """Returns the prepared file's path, downloading only the first time."""
    source = SOURCES[kind]
    path = FOLDER / source["file"]
    if where(kind):
        return where(kind) / source["file"]
    try:
        with tempfile.TemporaryFile() as temp:
            with urllib.request.urlopen(source["zip"], timeout=60) as response:
                shutil.copyfileobj(response, temp)
            temp.seek(0)
            data = temp.read()
        name = "online_retail_II.xlsx" if kind == "retail" else "bank-full.csv"
        member = find_member(data, name)
        if not member:
            raise DataError(f"{name} was not found in the downloaded archive.")
        head, rows = (retail_rows if kind == "retail" else bank_rows)(member)
        if not rows:
            raise DataError("No usable records were found.")
    except ImportError:
        raise DataError("Install openpyxl first: python -m pip install openpyxl")
    except (OSError, zipfile.BadZipFile, KeyError, ValueError, StopIteration) as error:
        raise DataError(f"Could not prepare the official data: {error}")
    FOLDER.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as file:
        csv.writer(file).writerows([head, *rows])
    meta = {"records": len(rows), "columns": len(head)}
    if kind == "retail":
        meta["invoices"] = len({r[0] for r in rows})
    (FOLDER / f"{kind}.json").write_text(json.dumps(meta))
    return path