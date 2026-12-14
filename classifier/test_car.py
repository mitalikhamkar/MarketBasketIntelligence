from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .car import evaluate, mine, parse_customers, predict, split
from .models import CustomerDataset

R = [[{"D": "High"}, "Yes"]] * 6 + [[{"D": "Low"}, "No"]] * 6


def csv_file(text):
    return SimpleUploadedFile("c.csv", text.encode())


class CarTests(TestCase):
    def test_rules_prediction_and_metrics(self):
        rules, trace, _ = mine(R, 20, 60)
        self.assertEqual([(r["items"], r["label"], r["support"], r["confidence"]) for r in rules],
                         [(("D=High",), "Yes", 50, 100), (("D=Low",), "No", 50, 100)])
        self.assertEqual(predict(rules, "No", {"D": "High"})[0], "Yes")
        self.assertEqual(predict(rules, "No", {"D": "Other"}), ("No", []))
        scores = evaluate(rules, "No", R)
        self.assertEqual((scores["tp"], scores["tn"], scores["f1"]), (6, 6, 100))

    def test_split_has_no_overlap(self):
        data = [[{"n": str(i)}, "Yes" if i % 2 else "No"] for i in range(20)]
        train, test = split(data)
        self.assertEqual((len(train), len(test)), (14, 6))
        self.assertFalse({r[0]["n"] for r in train} & {r[0]["n"] for r in test})

    def test_validation_and_page(self):
        with self.assertRaises(ValueError):
            parse_customers(csv_file("A,B\n1,2\n"))
        data = parse_customers(csv_file(
            "Customer_ID,D,PromotionResponse\n1,High,YES\n2,Low,maybe\n3,,no\n"))
        self.assertEqual(data["attributes"], ["D"])
        self.assertEqual(data["records"], [[{"D": "High"}, "Yes"], [{}, "No"]])
        self.client.post("/classifier/", {"file": csv_file("D,PromotionResponse\nHigh,Yes\nLow,No\n")})
        pk = CustomerDataset.objects.get().pk
        page = self.client.get("/classifier/", {"dataset": pk, "run": 1, "a0": "High"})
        self.assertContains(page, "Prediction: Yes")
        self.assertContains(page, "No scores are shown")