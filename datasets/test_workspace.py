import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.sessions.models import Session
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.utils import timezone

from classifier.models import CustomerDataset

from .models import Dataset, TransactionItem
from .workspace import cleanup, purge_legacy

TX = b"Transaction_ID,Product\n" + b"".join(b"T%d,Tea\nT%d,Milk\n" % (n, n) for n in range(8))
CUSTOMERS = b"D,PromotionResponse\n" + b"High,Yes\nLow,No\n" * 6


class WorkspaceTests(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = mock.patch("datasets.workspace.ROOT", Path(folder.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.root = Path(folder.name)

    def up(self, client, data=TX, url="/datasets/"):
        return client.post(url, {"file": SimpleUploadedFile("f.csv", data)}, follow=True)

    def test_transactions_reuse_and_recover(self):
        client = Client()
        self.up(client)
        self.up(client)  # same file again
        self.assertEqual((Dataset.objects.count(), TransactionItem.objects.count()), (1, 16))
        for support in (10, 30, 50):
            client.get("/analytics/", {"run": 1, "support": support, "compare": 90, "confidence": 50})
        client.get("/datasets/preprocessing/")
        self.assertEqual(TransactionItem.objects.count(), 16)
        self.assertEqual(client.cookies["sessionid"]["max-age"], 86400)
        pk = Dataset.objects.get().pk
        self.assertEqual(client.get("/analytics/").context["dataset"].pk, pk)  # after navigating
        self.assertTrue(client.get(f"/analytics/reports/basket/{pk}/pdf/").content.startswith(b"%PDF"))
        self.assertEqual(len(list(self.root.rglob("tx_*.csv"))), 1)

    def test_classification_reuse(self):
        client = Client()
        self.up(client, CUSTOMERS, "/classifier/")
        self.up(client, CUSTOMERS, "/classifier/")
        self.assertEqual(CustomerDataset.objects.count(), 1)
        client.get("/classifier/", {"run": 1})
        pk = CustomerDataset.objects.get().pk
        self.assertTrue(client.get(f"/analytics/reports/customer/{pk}/pdf/").content.startswith(b"%PDF"))

    def test_visitors_are_separate(self):
        first, second = Client(), Client()
        self.up(first)
        pk = Dataset.objects.get().pk
        self.assertEqual(second.get("/analytics/", {"dataset": pk}).status_code, 404)
        self.assertEqual(second.get(f"/analytics/reports/basket/{pk}/pdf/").status_code, 404)
        self.up(second)  # the same file is a separate copy for another visitor
        self.assertEqual(Dataset.objects.count(), 2)

    def test_cleanup_removes_only_expired(self):
        keep, gone = Client(), Client()
        self.up(keep)
        self.up(gone, TX + b"T99,Eggs\n")
        Dataset.objects.create(filename="old.csv", total_rows=1, warnings=[])  # legacy data
        dead = Dataset.objects.exclude(session_key=keep.session.session_key).exclude(session_key="").get()
        Session.objects.filter(session_key=dead.session_key).update(
            expire_date=timezone.now() - timezone.timedelta(minutes=1))
        self.assertEqual(cleanup(), 1)
        self.assertEqual(sorted(Dataset.objects.values_list("filename", flat=True)), ["f.csv", "old.csv"])  # legacy row untouched
        self.assertEqual(len(list(self.root.rglob("tx_*.csv"))), 1)
        self.assertEqual(TransactionItem.objects.count(), 16)

    def test_new_visitor_sees_nothing_of_old_data(self):
        Dataset.objects.create(filename="old.csv", total_rows=1, warnings=[])  # pre-session data
        CustomerDataset.objects.create(filename="old_c.csv", attributes=[], records=[])
        page = Client().get("/")
        self.assertEqual((page.context["transactions"], page.context["dataset_count"],
                          page.context["customer_count"]), (0, 0, 0))
        self.assertContains(page, "No analysis data yet")
        self.assertEqual(Client().get("/analytics/").context["dataset"], None)
        self.assertEqual(purge_legacy(), 2)