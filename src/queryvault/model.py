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

    def validate(self) -> None:
        if not self.id or len(self.id) > 80 or not all(c.isalnum() or c in "-_" for c in self.id):
            raise ValueError("Invalid query ID")
        if not self.title.strip() or len(self.title) > 120:
            raise ValueError("Title must be 1–120 characters")
        if self.dialect not in DIALECTS:
            raise ValueError("Invalid SQL dialect")
        if not self.category.strip() or len(self.category) > 60 or self.category.casefold() == "all":
            raise ValueError("Category must be 1–60 characters and cannot be 'All'")
        if len(self.description) > 2000:
            raise ValueError("Description must be at most 2000 characters")
        if not self.sql.strip() or len(self.sql) > MAX_SQL:
            raise ValueError("SQL must be 1–100,000 characters")
        if any(not c.isprintable() for c in self.title + self.category):
            raise ValueError("Title and category must contain printable text")
        if any(not c.isprintable() and c not in "\n\t" for c in self.description + self.sql):
            raise ValueError("Description and SQL contain unsupported control characters")

    @classmethod
    def custom(cls, title: str, dialect: str, category: str, description: str, sql: str) -> "Query":
        query = cls(
            "user-" + uuid4().hex,
            title.strip(),
            dialect,
            category.strip(),
            description.strip(),
            sql.strip(),
        )
        query.validate()
        return query
