"""
Schema-generation "agent".

This is a deterministic, keyword-based placeholder standing in for a real
LLM call (e.g. the Anthropic Messages API). It exists so the endpoint is
fully testable without an API key or network access, and so the contract
between frontend and backend can be nailed down and tested independently
of prompt-engineering work.

To swap in a real LLM: replace the body of `generate_schema_from_prompt`
with a call to your model, parse its (ideally structured/JSON-mode)
response into the same `SchemaBlueprint` shape, and everything downstream
(the view, serializers, tests) keeps working unchanged.
"""
from dataclasses import dataclass, field


@dataclass
class ColumnBlueprint:
    name: str
    type: str
    nullable: bool = False
    is_primary_key: bool = False
    is_foreign_key: bool = False
    references: str | None = None


@dataclass
class TableBlueprint:
    name: str
    columns: list[ColumnBlueprint]
    has_indexes: bool = True

    @property
    def has_primary_key(self) -> bool:
        return any(c.is_primary_key for c in self.columns)


@dataclass
class SchemaBlueprint:
    name: str
    description: str
    tables: list[TableBlueprint] = field(default_factory=list)
    relationships: int = 0
    reply: str = ""


def _pk() -> ColumnBlueprint:
    return ColumnBlueprint(name="id", type="uuid", is_primary_key=True)


def _timestamps() -> list[ColumnBlueprint]:
    return [
        ColumnBlueprint(name="created_at", type="datetime"),
        ColumnBlueprint(name="updated_at", type="datetime"),
    ]


_TEMPLATES = {
    "blog": SchemaBlueprint(
        name="Blog Platform",
        description="A blogging system with posts, authors, and comments.",
        relationships=2,
        reply="I've designed a blog schema with posts, authors, and comments, linked by foreign keys.",
        tables=[
            TableBlueprint("authors", [_pk(), ColumnBlueprint("name", "string"), ColumnBlueprint("bio", "text", nullable=True), *_timestamps()]),
            TableBlueprint("posts", [
                _pk(), ColumnBlueprint("title", "string"), ColumnBlueprint("body", "text"),
                ColumnBlueprint("author_id", "uuid", is_foreign_key=True, references="authors.id"),
                ColumnBlueprint("published", "boolean"), *_timestamps(),
            ]),
            TableBlueprint("comments", [
                _pk(), ColumnBlueprint("post_id", "uuid", is_foreign_key=True, references="posts.id"),
                ColumnBlueprint("author_name", "string"), ColumnBlueprint("body", "text"), *_timestamps(),
            ]),
        ],
    ),
    "ecommerce": SchemaBlueprint(
        name="E-Commerce Store",
        description="Products, orders, and customers for an online store.",
        relationships=3,
        reply="Here's a store schema: products, customers, orders, and order line items.",
        tables=[
            TableBlueprint("products", [_pk(), ColumnBlueprint("name", "string"), ColumnBlueprint("price_cents", "integer"), ColumnBlueprint("stock", "integer"), *_timestamps()]),
            TableBlueprint("customers", [_pk(), ColumnBlueprint("email", "string"), ColumnBlueprint("name", "string"), *_timestamps()]),
            TableBlueprint("orders", [
                _pk(), ColumnBlueprint("customer_id", "uuid", is_foreign_key=True, references="customers.id"),
                ColumnBlueprint("status", "string"), ColumnBlueprint("total_cents", "integer"), *_timestamps(),
            ]),
            TableBlueprint("order_items", [
                _pk(), ColumnBlueprint("order_id", "uuid", is_foreign_key=True, references="orders.id"),
                ColumnBlueprint("product_id", "uuid", is_foreign_key=True, references="products.id"),
                ColumnBlueprint("quantity", "integer"),
            ]),
        ],
    ),
    "task": SchemaBlueprint(
        name="Task Manager",
        description="Projects, tasks, and assignees for a task-tracking tool.",
        relationships=2,
        reply="I've modeled a task manager with projects, tasks, and assignees.",
        tables=[
            TableBlueprint("projects", [_pk(), ColumnBlueprint("name", "string"), *_timestamps()]),
            TableBlueprint("tasks", [
                _pk(), ColumnBlueprint("project_id", "uuid", is_foreign_key=True, references="projects.id"),
                ColumnBlueprint("title", "string"), ColumnBlueprint("status", "string"),
                ColumnBlueprint("assignee_email", "string", nullable=True), *_timestamps(),
            ]),
        ],
    ),
}

_DEFAULT = SchemaBlueprint(
    name="Custom System",
    description="A general-purpose starting schema — refine it by describing more detail.",
    relationships=1,
    reply=(
        "I've put together a starting schema based on your description. Tell me more about "
        "the entities involved and I'll refine it further."
    ),
    tables=[
        TableBlueprint("records", [_pk(), ColumnBlueprint("title", "string"), ColumnBlueprint("data", "json"), *_timestamps()]),
        TableBlueprint("tags", [_pk(), ColumnBlueprint("record_id", "uuid", is_foreign_key=True, references="records.id"), ColumnBlueprint("label", "string")]),
    ],
)

_KEYWORDS = {
    "blog": ["blog", "article", "post"],
    "ecommerce": ["store", "shop", "ecommerce", "e-commerce", "product", "order"],
    "task": ["task", "todo", "to-do", "project management", "kanban"],
}


def generate_schema_from_prompt(prompt: str) -> SchemaBlueprint:
    lowered = prompt.lower()
    for template_key, keywords in _KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            return _TEMPLATES[template_key]
    return _DEFAULT
