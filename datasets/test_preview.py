from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase


class PreprocessingPageTests(TestCase):
    def test_page_gets_and_shows_the_selected_data(self):
        rows = "".join(f"T{n},Item{n % 12}\nT{n},Bread\n" for n in range(45))
        data = ("Transaction_ID,Product\n" + rows).encode()
        self.client.post("/datasets/", {"file": SimpleUploadedFile("x.csv", data)})
        page = self.client.get("/datasets/preprocessing/")
        self.assertTemplateUsed(page, "datasets/preprocessing.html")
        # Fails if preprocessing.html holds some other page's content.
        for heading in ["All baskets (45)", "Transaction-item table (90 rows)",
                        "One-hot matrix"]:
            self.assertContains(page, heading)
        self.assertNotContains(page, "All cleaned records")
        self.assertEqual((len(page.context["preview"]), len(page.context["item_rows"]),
                          len(page.context["matrix"]), len(page.context["columns"])),
                         (45, 90, 45, 13))