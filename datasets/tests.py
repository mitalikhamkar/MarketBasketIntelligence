from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .models import Dataset

CSV = b"Transaction_ID,Product\nT001,Milk\nT001,Bread\nT001,milk\n,Eggs\nT002,\nT002,Bread\n"


class UploadTests(TestCase):
    def upload(self, data, name="a.csv"):
        return self.client.post("/datasets/", {"file": SimpleUploadedFile(name, data)}, follow=True)

    def test_cleaning_and_pages(self):
        response = self.upload(CSV)
        dataset = Dataset.objects.get()
        self.assertEqual((dataset.total_rows, dataset.items.count()), (6, 3))
        self.assertContains(response, "duplicate transaction-product")
        self.assertContains(self.client.get("/datasets/preprocessing/"), "[Milk, Bread]")

    def test_rejections_keep_nothing(self):
        for data, name in [(b"", "a.csv"), (b"A,B\n1,2\n", "a.csv"), (CSV, "a.txt")]:
            self.assertContains(self.upload(data, name), "Upload rejected")
        self.assertFalse(Dataset.objects.exists())