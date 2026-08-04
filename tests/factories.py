import factory
from factory.django import DjangoModelFactory

from apps.builder.models import Conversation, GeneratedSchema, GeneratedTable, Message
from apps.tenants.models import Tenant, TenantMembership
from apps.users.models import User


class TenantFactory(DjangoModelFactory):
    class Meta:
        model = Tenant

    name = factory.Sequence(lambda n: f"Tenant {n}")
    slug = factory.Sequence(lambda n: f"tenant-{n}")
    schema_name = factory.Sequence(lambda n: f"tenant_{n}")


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    full_name = factory.Faker("name")
    role = User.Role.DEVELOPER
    tenant = factory.SubFactory(TenantFactory)

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        self.set_password(extracted or "testpass123!")
        if create:
            self.save()

    @factory.post_generation
    def membership(self, create, extracted, **kwargs):
        if create and self.tenant_id:
            TenantMembership.objects.get_or_create(
                user=self, tenant=self.tenant, defaults={"role": TenantMembership.Role.ADMIN}
            )


class ConversationFactory(DjangoModelFactory):
    class Meta:
        model = Conversation

    tenant = factory.SubFactory(TenantFactory)
    user = factory.SubFactory(UserFactory)


class MessageFactory(DjangoModelFactory):
    class Meta:
        model = Message

    conversation = factory.SubFactory(ConversationFactory)
    role = Message.Role.USER
    content = factory.Faker("sentence")


class GeneratedSchemaFactory(DjangoModelFactory):
    class Meta:
        model = GeneratedSchema

    tenant = factory.SubFactory(TenantFactory)
    name = factory.Sequence(lambda n: f"Schema {n}")
    description = factory.Faker("sentence")


class GeneratedTableFactory(DjangoModelFactory):
    class Meta:
        model = GeneratedTable

    schema = factory.SubFactory(GeneratedSchemaFactory)
    name = factory.Sequence(lambda n: f"table_{n}")
    columns = factory.LazyFunction(lambda: [
        {"name": "id", "type": "uuid", "nullable": False, "is_primary_key": True, "is_foreign_key": False, "references": None},
        {"name": "title", "type": "string", "nullable": False, "is_primary_key": False, "is_foreign_key": False, "references": None},
    ])
