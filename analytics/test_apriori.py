from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from datasets.models import Dataset

from .apriori import (association_rules, generate_candidates, min_count,
                      parse_percent, run_apriori)

B = [["Bread", "Butter", "Milk"], ["Bread", "Butter"], ["Bread", "Milk"],
     ["Bread", "Butter", "Jam"], ["Bread", "Jam"], ["Eggs"]]


class AprioriTests(TestCase):
    def test_levels_support_and_pruning(self):
        result = run_apriori(B, 30)
        one, two, three = result["levels"]
        self.assertEqual(result["min_count"], 2)
        self.assertEqual(result["frequent"][("Bread",)], 5)
        self.assertAlmostEqual(one["rows"][0]["percent"], 500 / 6)
        self.assertEqual((one["frequent"], two["generated"], two["frequent"]), (4, 6, 3))
        self.assertEqual((len(three["pruned"]), three["rows"]), (3, []))

    def test_higher_level_candidates(self):
        kept, pruned = generate_candidates([("A", "B"), ("A", "C"), ("B", "C")])
        self.assertEqual((kept, pruned), ([("A", "B", "C")], []))

    def test_rules_confidence_lift(self):
        result = run_apriori(B, 30)
        rules = {(r["left"], r["right"]): r for r in association_rules(result, 60)}
        rule = rules[("Butter",), ("Bread",)]
        self.assertEqual((rule["confidence"], rule["lift"]), (100, 1.2))
        self.assertLess(len(association_rules(result, 80)), len(rules))

    def test_thresholds_and_invalid_input(self):
        self.assertEqual(min_count("28", 25), 7)  # floats would give 8
        self.assertGreater(len(run_apriori(B, 30)["frequent"]), len(run_apriori(B, 50)["frequent"]))
        for bad in ["", "abc", "0", "101", "nan"]:
            with self.assertRaises(ValueError):
                parse_percent(bad, "Support")
        with self.assertRaises(ValueError):
            run_apriori([], 30)


class IsolationTests(TestCase):
    def upload(self, name, a, b):
        data = f"Transaction_ID,Product\n1,{a}\n1,{b}\n".encode()
        self.client.post("/datasets/", {"file": SimpleUploadedFile(name, data)})
        return Dataset.objects.first().pk

    def test_two_datasets_never_mix(self):
        a = self.upload("a.csv", "Apple", "Banana")
        b = self.upload("b.csv", "Carrot", "Daikon")
        for pk, mine, other in [(a, "Apple", "Carrot"), (b, "Carrot", "Apple"), (a, "Apple", "Carrot")]:
            for url in ["/analytics/", "/datasets/preprocessing/"]:
                page = self.client.get(url, {"dataset": pk, "run": 1})
                self.assertContains(page, mine)
                self.assertNotContains(page, other)
        self.client.post(f"/datasets/delete/{b}/")
        self.assertEqual(list(Dataset.objects.values_list("pk", flat=True)), [a])
        self.assertEqual(self.client.get("/analytics/", {"dataset": b}).status_code, 404)