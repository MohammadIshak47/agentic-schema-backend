import pytest
from rest_framework import status

from apps.dynamicdata.models import DynamicRecord
from tests.factories import GeneratedTableFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def table(tenant):
    return GeneratedTableFactory(schema__tenant=tenant, name="products")


class TestListRows:
    def test_list_returns_paginated_rows_for_the_table(self, auth_client, tenant, table):
        for i in range(3):
            DynamicRecord.objects.create(tenant=tenant, table=table, data={"title": f"Item {i}"})

        response = auth_client.get("/api/v1/data/products/")

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["count"] == 3
        assert len(body["results"]) == 3
        assert all("title" in row for row in body["results"])

    def test_list_404s_for_an_unknown_table(self, auth_client):
        response = auth_client.get("/api/v1/data/nonexistent/")
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_list_does_not_leak_rows_from_another_tenant(self, auth_client, other_tenant, table):
        from tests.factories import GeneratedTableFactory as GT

        foreign_table = GT(schema__tenant=other_tenant, name="products")
        DynamicRecord.objects.create(tenant=other_tenant, table=foreign_table, data={"title": "Not yours"})

        response = auth_client.get("/api/v1/data/products/")

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["count"] == 0

    def test_search_filters_rows_by_content(self, auth_client, tenant, table):
        DynamicRecord.objects.create(tenant=tenant, table=table, data={"title": "Blue Widget"})
        DynamicRecord.objects.create(tenant=tenant, table=table, data={"title": "Red Gadget"})

        response = auth_client.get("/api/v1/data/products/", {"search": "widget"})

        results = response.json()["results"]
        assert len(results) == 1
        assert results[0]["title"] == "Blue Widget"


class TestCreateRow:
    def test_create_row_persists_arbitrary_column_data(self, auth_client, tenant, table):
        response = auth_client.post(
            "/api/v1/data/products/", {"title": "New Product", "price": 1999}, format="json"
        )

        assert response.status_code == status.HTTP_201_CREATED
        body = response.json()
        assert body["title"] == "New Product"
        assert body["price"] == 1999
        assert DynamicRecord.objects.filter(tenant=tenant, table=table).count() == 1

    def test_create_rejects_a_non_object_payload(self, auth_client, table):
        response = auth_client.post("/api/v1/data/products/", ["not", "an", "object"], format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST


class TestUpdateAndDeleteRow:
    def test_partial_update_merges_fields(self, auth_client, tenant, table):
        record = DynamicRecord.objects.create(tenant=tenant, table=table, data={"title": "Old", "price": 100})

        response = auth_client.patch(f"/api/v1/data/products/{record.id}/", {"price": 200}, format="json")

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["title"] == "Old"
        assert body["price"] == 200

    def test_delete_removes_the_row(self, auth_client, tenant, table):
        record = DynamicRecord.objects.create(tenant=tenant, table=table, data={"title": "Gone soon"})

        response = auth_client.delete(f"/api/v1/data/products/{record.id}/")

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not DynamicRecord.objects.filter(id=record.id).exists()

    def test_cannot_update_a_row_belonging_to_another_tenant(self, auth_client, other_tenant):
        from tests.factories import GeneratedTableFactory as GT

        foreign_table = GT(schema__tenant=other_tenant, name="products")
        foreign_record = DynamicRecord.objects.create(tenant=other_tenant, table=foreign_table, data={"title": "Not yours"})

        response = auth_client.patch(
            f"/api/v1/data/products/{foreign_record.id}/", {"title": "Hijacked"}, format="json"
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestTableRegistry:
    def test_registry_lists_only_deployed_schema_tables(self, auth_client, tenant):
        from tests.factories import GeneratedSchemaFactory, GeneratedTableFactory

        deployed = GeneratedSchemaFactory(tenant=tenant, status="deployed")
        draft = GeneratedSchemaFactory(tenant=tenant, status="draft")
        GeneratedTableFactory(schema=deployed, name="orders")
        GeneratedTableFactory(schema=draft, name="drafts_only")

        response = auth_client.get("/api/v1/data/")

        assert response.status_code == status.HTTP_200_OK
        names = {t["name"] for t in response.json()}
        assert names == {"orders"}

    def test_registry_includes_column_names_and_types(self, auth_client, tenant):
        from tests.factories import GeneratedSchemaFactory, GeneratedTableFactory

        schema = GeneratedSchemaFactory(tenant=tenant, status="deployed")
        GeneratedTableFactory(schema=schema, name="widgets")

        response = auth_client.get("/api/v1/data/")

        entry = next(t for t in response.json() if t["name"] == "widgets")
        assert entry["columnCount"] == 2
        assert {c["name"] for c in entry["columns"]} == {"id", "title"}

    def test_registry_requires_authentication(self, api_client):
        response = api_client.get("/api/v1/data/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
