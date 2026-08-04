import uuid

from django.db import models


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="conversations")
    user = models.ForeignKey("users.User", on_delete=models.CASCADE, related_name="conversations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user", "User"
        SCHEMA_AGENT = "schema_agent", "Schema agent"
        SYSTEM = "system", "System"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=20, choices=Role.choices)
    content = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["timestamp"]


class GeneratedSchema(models.Model):
    class ValidationStatus(models.TextChoices):
        VALID = "valid", "Valid"
        WARNING = "warning", "Warning"
        ERROR = "error", "Error"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        DEPLOYED = "deployed", "Deployed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="schemas")
    conversation = models.ForeignKey(
        Conversation, on_delete=models.SET_NULL, null=True, blank=True, related_name="schemas"
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    relationships = models.PositiveIntegerField(default=0)
    total_indexes = models.PositiveIntegerField(default=0)
    validation_status = models.CharField(
        max_length=20, choices=ValidationStatus.choices, default=ValidationStatus.VALID
    )
    warnings = models.JSONField(default=list, blank=True)
    ddl = models.JSONField(default=list, blank=True)
    api_spec = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    deployed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class GeneratedTable(models.Model):
    """A table within a generated schema. Once the schema is deployed,
    rows for this table are stored via dynamicdata.DynamicRecord — see
    that app's module docstring for why JSON-row storage was chosen over
    runtime DDL.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schema = models.ForeignKey(GeneratedSchema, on_delete=models.CASCADE, related_name="tables")
    name = models.CharField(max_length=255)
    columns = models.JSONField(default=list)  # [{name, type, nullable, isPrimaryKey, isForeignKey, references}]
    has_primary_key = models.BooleanField(default=True)
    has_indexes = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["schema", "name"], name="unique_table_name_per_schema")
        ]
        ordering = ["name"]

    def __str__(self):
        return f"{self.schema.name}.{self.name}"
