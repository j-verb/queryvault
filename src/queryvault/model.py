"""Query records and validation shared by the CLI, editor and import path."""

from dataclasses import dataclass
from uuid import uuid4

DIALECTS = ("general", "sqlite", "postgresql")
CATEGORIES = (
    "Basics",
    "Joins",
    "Aggregates",
    "CTEs",
    "Window functions",
    "Data quality",
    "Schema",
    "Performance",
    "Transactions",
    "Administration",
)
MAX_SQL = 100_000


@dataclass(frozen=True)
class Query:
    id: str
    title: str
    dialect: str
    category: str
    description: str
    sql: str
    builtin: bool = False
    tags: str = ""

    @property
    def tag_list(self) -> tuple[str, ...]:
        return tuple(t.strip() for t in self.tags.split(",") if t.strip())

    def validate(self) -> None:
        if not self.id or len(self.id) > 80 or not all(c.isalnum() or c in "-_" for c in self.id):
            raise ValueError("Invalid query ID")
        if not self.title.strip() or len(self.title) > 120:
            raise ValueError("Title must be 1–120 characters")
        if self.dialect not in DIALECTS:
            raise ValueError("Invalid SQL dialect")
        if not self.category.strip() or len(self.category) > 60 or self.category.casefold() == "all":
            raise ValueError("Category must be 1–60 characters and cannot be 'All'")
        if len(self.tags) > 300 or any(not c.isprintable() for c in self.tags):
            raise ValueError("Tags must be printable and at most 300 characters")
        if len(self.tag_list) > 15 or any(len(t) > 40 for t in self.tag_list):
            raise ValueError("Use up to 15 tags, each at most 40 characters")
        if len({t.casefold() for t in self.tag_list}) != len(self.tag_list):
            raise ValueError("Tags must be unique")
        if len(self.description) > 2000:
            raise ValueError("Description must be at most 2000 characters")
        if not self.sql.strip() or len(self.sql) > MAX_SQL:
            raise ValueError("SQL must be 1–100,000 characters")
        if any(not c.isprintable() for c in self.title + self.category):
            raise ValueError("Title and category must contain printable text")
        if any(not c.isprintable() and c not in "\n\t" for c in self.description + self.sql):
            raise ValueError("Description and SQL contain unsupported control characters")

    @classmethod
    def custom(
        cls, title: str, dialect: str, category: str, description: str, sql: str, tags: str = ""
    ) -> "Query":
        query = cls(
            "user-" + uuid4().hex,
            title.strip(),
            dialect,
            category.strip(),
            description.strip(),
            sql.strip(),
            tags=tags.strip(),
        )
        query.validate()
        return query
