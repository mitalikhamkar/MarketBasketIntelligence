from django.test import TestCase
from django.urls import reverse


class DashboardTests(TestCase):
    def test_dashboard_shows_empty_database_metrics(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["stats"]["total_transactions"], 0)
        self.assertEqual(response.context["stats"]["frequent_itemsets"], 0)
        self.assertEqual(response.context["stats"]["association_rules"], 0)
        self.assertIsNone(response.context["stats"]["average_confidence"])
        self.assertEqual(response.context["chart_data"]["transaction_distribution"]["labels"], [])
        self.assertContains(response, "No analysis data yet")

    def test_sidebar_destinations_are_available(self):
        destinations = (
            ("dashboard", "Dashboard"),
            ("datasets:index", "Datasets"),
            ("preprocessing", "Data Preprocessing"),
            ("rules", "Association Rules"),
            ("reports", "Reports"),
            ("settings", "Settings"),
        )

        for route_name, page_title in destinations:
            with self.subTest(page_title=page_title):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, page_title)
