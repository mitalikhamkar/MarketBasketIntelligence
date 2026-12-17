"""The tiny rows here are TEST FIXTURES in the raw UCI layouts, not real data."""
import io
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from openpyxl import Workbook

from classifier.car import parse_customers

from .real_data import CATEGORIES, bank_rows, retail_rows
from .services import DatasetError, parse_csv


def as_csv(head, rows):
    text = "\n".join(",".join(map(str, r)) for r in [head, *rows])
    return SimpleUploadedFile("x.csv", text.encode())


class RealDataTests(TestCase):
    def test_retail_cleaning_then_upload_and_apriori(self):
        book = Workbook()
        book.active.append(["Invoice", "StockCode", "Description", "Quantity", "Price"])
        for number in ["1", "2", "C3"]:
            for row in [["100", "TEA"], ["101", "CUP"], ["101", "CUP"], ["POST", "POSTAGE"]]:
                book.active.append([number, *row, 1, 2])
        buffer = io.BytesIO()
        book.save(buffer)
        head, rows = retail_rows(buffer.getvalue())
        self.assertEqual(rows, [["1", "CUP"], ["1", "TEA"], ["2", "CUP"], ["2", "TEA"]])
        self.client.post("/datasets/", {"file": as_csv(head, rows)})
        page = self.client.get("/analytics/", {"run": 1, "support": 50, "compare": 100,
                                               "confidence": 60})
        self.assertEqual(page.context["rule_count"], 2)

    def test_bank_conversion_then_upload(self):
        raw = ";".join(CATEGORIES + ["duration", "y"]) + "\n"
        raw += "".join(";".join(["unknown"] + ["a"] * 8 + ["9", y]) + "\n" for y in ["yes", "no"] * 6)
        head, rows = bank_rows(raw.encode())
        self.assertNotIn("duration", head)
        data = parse_customers(as_csv(head, rows))
        self.assertEqual(len(data["records"]), 12)
        self.assertNotIn("job", data["records"][0][0])

    def test_column_aliases(self):
        result = parse_csv(as_csv(["InvoiceNo", "Description"], [[1, "Tea"]]))
        self.assertEqual(result["items"], [("1", "Tea")])
        with self.assertRaises(DatasetError):
            parse_csv(as_csv(["Invoice", "OrderID", "Item"], [[1, 2, "Tea"]]))
        self.assertEqual(parse_customers(as_csv(["job", "y"], [["a", "yes"]]))["records"],
                         [[{"job": "a"}, "Yes"]])
        with self.assertRaises(ValueError):
            parse_customers(as_csv(["job", "outcome"], [["a", "yes"]]))
        self.assertTrue(parse_customers(as_csv(["job", "outcome"], [["a", "no"]]), "Outcome"))

    def test_download_failure_is_reported(self):
        with mock.patch("datasets.real_data.FOLDER") as folder, mock.patch(
                "urllib.request.urlopen", side_effect=OSError("offline")):
            folder.__truediv__.return_value.exists.return_value = False
            page = self.client.get("/datasets/real/bank/", follow=True)
        self.assertContains(page, "Could not prepare the official data")