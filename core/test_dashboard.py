from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase


class DashboardTests(TestCase):
    def test_empty_then_real_values(self):
        page = self.client.get("/")
        self.assertContains(page, "No analysis performed yet")
        self.assertEqual(page.context["transactions"], 0)
        data = b"Transaction_ID,Product\n1,Tea\n1,Milk\n2,Tea\n2,Milk\n"
        self.client.post("/datasets/", {"file": SimpleUploadedFile("shop.csv", data)})
        self.client.get("/analytics/", {"run": 1, "support": 50, "compare": 100, "confidence": 60})
        page = self.client.get("/")
        self.assertEqual((page.context["transactions"], page.context["products"],
                          page.context["basket"]["itemsets"], page.context["basket"]["rules"]),
                         (2, 2, 3, 2))