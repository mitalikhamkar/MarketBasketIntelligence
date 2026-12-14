from django.db import models


class CustomerDataset(models.Model):
    """Classification data, fully separate from transaction datasets."""
    filename = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    attributes = models.JSONField()
    records = models.JSONField()  # [[{attribute: value}, "Yes" or "No"], ...]
    warnings = models.JSONField(default=list)

    class Meta:
        ordering = ["-id"]