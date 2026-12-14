from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from datasets.models import Dataset


class ReportAndPreviewTests(TestCase):
    def upload(self, name, product):
        rows = "".join(f"T{n},{product}{n % 15}\nT{n},Bread\n" for n in range(30))
        data = ("Transaction_ID,Product\n" + rows).encode()
        self.client.post("/datasets/", {"file": SimpleUploadedFile(name, data)})
        return Dataset.objects.first().pk

    def test_all_data_and_isolated_reports(self):
        a, b = self.upload("a.csv", "Apple"), self.upload("b.csv", "Carrot")
        page = self.client.get("/datasets/preprocessing/", {"dataset": a})
        self.assertEqual((len(page.context["preview"]), len(page.context["matrix"]),
                          len(page.context["columns"])), (30, 30, 16))
        url = f"/analytics/reports/basket/{a}/"
        self.assertEqual(self.client.get(url + "pdf/").status_code, 409)
        self.client.get("/analytics/", {"dataset": a, "run": 1, "support": 5, "compare": 50,
                                        "confidence": 60})
        self.assertTrue(self.client.get(url + "pdf/").content.startswith(b"%PDF"))
        text = self.client.get(url + "itemsets/").content.decode("utf-8-sig")
        self.assertTrue(text.startswith("Level,Itemset,Count,Support"))
        self.assertIn("Apple", text)
        self.assertNotIn("Carrot", text)
        self.assertEqual(self.client.get(f"/analytics/reports/basket/{b}/pdf/").status_code, 409)

    def test_classification_report(self):
        data = b"D,PromotionResponse\n" + b"High,Yes\nLow,No\n" * 6
        response = self.client.post("/classifier/", {"file": SimpleUploadedFile("c.csv", data)},
                                    follow=True)
        pk = response.context["dataset"].pk
        self.client.get("/classifier/", {"dataset": pk, "run": 1})
        url = f"/analytics/reports/customer/{pk}/"
        self.assertTrue(self.client.get(url + "pdf/").content.startswith(b"%PDF"))
        self.assertContains(self.client.get(url + "rules/"), "D=High")
        self.assertContains(self.client.get(url + "evaluation/"), "Accuracy")