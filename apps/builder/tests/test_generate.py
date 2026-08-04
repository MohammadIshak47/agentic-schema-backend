import pytest
from rest_framework import status

from apps.builder.models import GeneratedSchema
from tests.factories import GeneratedSchemaFactory

pytestmark = pytest.mark.django_db


class TestGenerateSchema:
    def test_generate_creates_a_schema_matching_the_prompt_domain(self, auth_client, tenant):
        response = auth_client.post(
            "/api/v1/conversations/generate/", {"prompt": "I need a blog with posts and comments"}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["reply"]
        assert body["schema"]["name"] == "Blog Platform"
        table_names = {t["name"] for t in body["schema"]["tables"]}
        assert {"authors", "posts", "comments"} <= table_names

        schema = GeneratedSchema.objects.get(id=body["schema"]["id"])
        assert schema.tenant_id == tenant.id
        assert schema.status == GeneratedSchema.Status.DRAFT

    def test_generate_falls_back_to_a_default_schema_for_unrecognized_prompts(self, auth_client):
        response = auth_client.post(
            "/api/v1/conversations/generate/", {"prompt": "something entirely unrelated"}, format="json"
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["schema"]["name"] == "Custom System"

    def test_generate_rejects_an_empty_prompt(self, auth_client):
        response = auth_client.post("/api/v1/conversations/generate/", {"prompt": "   "}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_generate_requires_authentication(self, api_client):
        response = api_client.post("/api/v1/conversations/generate/", {"prompt": "a blog"}, format="json")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_generate_reuses_an_existing_conversation(self, auth_client):
        first = auth_client.post(
            "/api/v1/conversations/generate/", {"prompt": "a blog"}, format="json"
        ).json()

        second = auth_client.post(
            "/api/v1/conversations/generate/",
            {"prompt": "add tags", "conversationId": first["conversationId"]},
            format="json",
        ).json()

        assert second["conversationId"] == first["conversationId"]


class TestDeploySchema:
    def test_deploy_marks_schema_as_deployed(self, auth_client, tenant):
        schema = GeneratedSchemaFactory(tenant=tenant)

        response = auth_client.post(f"/api/v1/schemas/{schema.id}/deploy/")

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "deployed"

        schema.refresh_from_db()
        assert schema.status == GeneratedSchema.Status.DEPLOYED
        assert schema.deployed_at is not None

    def test_deploy_is_scoped_to_the_caller_tenant(self, auth_client, other_tenant):
        foreign_schema = GeneratedSchemaFactory(tenant=other_tenant)

        response = auth_client.post(f"/api/v1/schemas/{foreign_schema.id}/deploy/")

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestSchemaListAndDetail:
    def test_list_returns_only_the_tenants_schemas(self, auth_client, tenant, other_tenant):
        GeneratedSchemaFactory(tenant=tenant, name="Mine")
        GeneratedSchemaFactory(tenant=other_tenant, name="Not mine")

        response = auth_client.get("/api/v1/schemas/")

        results = response.json()["results"] if isinstance(response.json(), dict) else response.json()
        names = {s["name"] for s in results}
        assert names == {"Mine"}

    def test_detail_returns_nested_tables(self, auth_client, tenant):
        from tests.factories import GeneratedTableFactory

        schema = GeneratedSchemaFactory(tenant=tenant)
        GeneratedTableFactory(schema=schema, name="widgets")

        response = auth_client.get(f"/api/v1/schemas/{schema.id}/")

        assert response.status_code == status.HTTP_200_OK
        table_names = {t["name"] for t in response.json()["tables"]}
        assert table_names == {"widgets"}

    def test_detail_404s_for_another_tenants_schema(self, auth_client, other_tenant):
        schema = GeneratedSchemaFactory(tenant=other_tenant)
        response = auth_client.get(f"/api/v1/schemas/{schema.id}/")
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestRegenerateSchema:
    def test_regenerate_creates_a_new_schema_from_the_original_prompt(self, auth_client, tenant):
        first = auth_client.post(
            "/api/v1/conversations/generate/", {"prompt": "a blog with posts"}, format="json"
        ).json()

        response = auth_client.post(f"/api/v1/schemas/{first['schema']['id']}/regenerate/")

        assert response.status_code == status.HTTP_200_OK
        new_schema = response.json()["schema"]
        assert new_schema["id"] != first["schema"]["id"]
        assert new_schema["name"] == "Blog Platform"

    def test_regenerate_is_scoped_to_the_caller_tenant(self, auth_client, other_tenant):
        schema = GeneratedSchemaFactory(tenant=other_tenant)
        response = auth_client.post(f"/api/v1/schemas/{schema.id}/regenerate/")
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestTableUpdate:
    def test_patch_renames_a_table_and_edits_columns(self, auth_client, tenant):
        from tests.factories import GeneratedTableFactory

        schema = GeneratedSchemaFactory(tenant=tenant)
        table = GeneratedTableFactory(schema=schema, name="old_name")

        response = auth_client.patch(
            f"/api/v1/schemas/{schema.id}/tables/{table.id}/",
            {"name": "new_name", "columns": [{"name": "id", "type": "uuid", "is_primary_key": True}]},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["name"] == "new_name"
        assert body["hasPrimaryKey"] is True

        table.refresh_from_db()
        assert table.name == "new_name"

    def test_patch_404s_for_a_table_in_another_tenants_schema(self, auth_client, other_tenant):
        from tests.factories import GeneratedTableFactory

        schema = GeneratedSchemaFactory(tenant=other_tenant)
        table = GeneratedTableFactory(schema=schema)

        response = auth_client.patch(
            f"/api/v1/schemas/{schema.id}/tables/{table.id}/", {"name": "hijacked"}, format="json"
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestDashboardSummary:
    def test_summary_aggregates_schemas_and_tables(self, auth_client, tenant):
        from tests.factories import GeneratedTableFactory

        deployed = GeneratedSchemaFactory(tenant=tenant, status="deployed")
        GeneratedTableFactory(schema=deployed, name="a")
        GeneratedTableFactory(schema=deployed, name="b")
        GeneratedSchemaFactory(tenant=tenant, status="draft")

        response = auth_client.get("/api/v1/dashboard/summary/")

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["totalSchemas"] == 2
        assert body["totalTables"] == 2
        assert body["deployedSchemas"] == 1
        assert len(body["recentSystems"]) == 2

    def test_summary_requires_authentication(self, api_client):
        response = api_client.get("/api/v1/dashboard/summary/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
