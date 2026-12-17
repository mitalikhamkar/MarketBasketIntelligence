from django.core.management.base import BaseCommand

from datasets.workspace import cleanup


class Command(BaseCommand):
    help = "Deletes visitor workspaces (data, files, sessions) that expired after 24 hours."

    def handle(self, *args, **options):
        self.stdout.write(f"Removed {cleanup()} expired dataset(s).")