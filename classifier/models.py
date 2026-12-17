from django.db import models


class CustomerDataset(models.Model):
    """Classification data, fully separate from transaction datasets."""
    filename = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    attributes = models.JSONField()
    records = models.JSONField()  # [[{attribute: value}, "Yes" or "No"], ...]
    warnings = models.JSONField(default=list)
    session_key = models.CharField(max_length=40, blank=True, default="", db_index=True)
    content_hash = models.CharField(max_length=64, blank=True, default="")

    def delete(self, *args, **kwargs):
        from datasets.workspace import remove_file
        remove_file("car", self)
        return super().delete(*args, **kwargs)

    class Meta:
        ordering = ["-id"]