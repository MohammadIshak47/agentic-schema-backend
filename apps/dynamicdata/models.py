"""
Row storage for AI-generated tables.

Design decision: rows are stored as JSON documents (`DynamicRecord.data`)
against a `GeneratedTable` registry, rather than issuing runtime `CREATE
TABLE` DDL per tenant schema. Reasons:

  1. Safety — building raw SQL around AI/user-controlled table and column
     *names* is an injection risk that's easy to get subtly wrong; a
     fixed, parameterized schema sidesteps it entirely.
  2. Portability — works identically on Postgres, MySQL, and SQLite,
     which matters since this project targets either Postgres or MySQL.
  3. Simplicity — no per-tenant migration management, no runtime schema
     migrations when the AI regenerates a table.

The tradeoff is query power: filtering/sorting on a specific JSON key
needs a JSON-aware query (fine for Postgres, weaker on MySQL/SQLite) and
DB-level constraints (uniqueness, FKs) inside `data` aren't enforced by
the database. For a production system at scale, promoting Postgres +
`django.contrib.postgres.indexes.GinIndex` on `data`, or moving to real
per-tenant DDL, are the natural next steps — noted here as a deliberate,
documented tradeoff rather than an oversight.
"""
import uuid

from django.db import models


class DynamicRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="dynamic_records")
    table = models.ForeignKey("builder.GeneratedTable", on_delete=models.CASCADE, related_name="records")
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["tenant", "table"])]

    def __str__(self):
        return f"{self.table.name}#{self.id}"
