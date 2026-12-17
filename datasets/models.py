from django.db import models


class Dataset(models.Model):
    """One validated upload. The raw CSV file itself is not kept."""
    filename = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    total_rows = models.PositiveIntegerField()
    warnings = models.JSONField(default=list)
    session_key = models.CharField(max_length=40, blank=True, default="", db_index=True)
    content_hash = models.CharField(max_length=64, blank=True, default="")

    def delete(self, *args, **kwargs):
        from .workspace import remove_file
        remove_file("tx", self)
        return super().delete(*args, **kwargs)

    class Meta:
        ordering = ["-id"]


class TransactionItem(models.Model):
    """Transaction-item table: one product in one basket."""
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="items")
    transaction_id = models.CharField(max_length=100)
    product = models.CharField(max_length=200)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(
            fields=["dataset", "transaction_id", "product"], name="unique_item_per_basket")]