"""Original, illustrative SQL examples. Names refer to hypothetical tables."""

from .model import Query


def _q(id: str, title: str, dialect: str, category: str, description: str, sql: str) -> Query:
    item = Query(id, title, dialect, category, description, sql.strip(), True)
    item.validate()
    return item


CATALOG = (
    _q(
        "select-columns",
        "Select specific columns",
        "general",
        "Basics",
        "Project only the columns you need rather than selecting every column.",
        "SELECT customer_id, name, email\nFROM customers;",
    ),
    _q(
        "where-filter",
        "Filter rows with WHERE",
        "general",
        "Basics",
        "Filter individual rows before aggregation. Text literals use single quotes.",
        "SELECT order_id, total\nFROM orders\nWHERE status = 'paid' AND total >= 100;",
    ),
    _q(
        "order-limit",
        "Sort and limit results",
        "general",
        "Basics",
        "Use a deterministic tie-breaker. LIMIT works in SQLite and PostgreSQL.",
        "SELECT order_id, total\nFROM orders\nORDER BY total DESC, order_id\nLIMIT 10;",
    ),
    _q(
        "distinct",
        "Find distinct values",
        "general",
        "Basics",
        "Return unique city values; NULL is treated as one distinct value.",
        "SELECT DISTINCT city\nFROM customers\nORDER BY city;",
    ),
    _q(
        "case",
        "Conditional labels with CASE",
        "general",
        "Basics",
        "CASE evaluates conditions in order. ELSE handles unmatched values.",
        "SELECT order_id, total,\n       CASE WHEN total >= 1000 THEN 'large'\n"
        "            WHEN total >= 100 THEN 'medium'\n            ELSE 'small' END AS size\n"
        "FROM orders;",
    ),
    _q(
        "coalesce",
        "Replace NULL for display",
        "general",
        "Basics",
        "COALESCE returns the first non-NULL expression; it does not update stored data.",
        "SELECT name, COALESCE(email, 'not supplied') AS email\nFROM customers;",
    ),
    _q(
        "inner-join",
        "INNER JOIN related tables",
        "general",
        "Joins",
        "Returns only rows that have matching join keys. Multiple matches can multiply rows.",
        "SELECT o.order_id, c.name, o.total\nFROM orders AS o\n"
        "JOIN customers AS c ON c.customer_id = o.customer_id;",
    ),
    _q(
        "left-join",
        "LEFT JOIN all customers",
        "general",
        "Joins",
        "Keep each customer even if no order matches. Unmatched order fields become NULL.",
        "SELECT c.customer_id, c.name, o.order_id\nFROM customers AS c\n"
        "LEFT JOIN orders AS o ON o.customer_id = c.customer_id;",
    ),
    _q(
        "not-exists",
        "Customers without orders",
        "general",
        "Joins",
        "NOT EXISTS avoids the NULL pitfalls of NOT IN and shows unmatched customers.",
        "SELECT c.customer_id, c.name\nFROM customers AS c\nWHERE NOT EXISTS (\n"
        "    SELECT 1 FROM orders AS o\n    WHERE o.customer_id = c.customer_id\n);",
    ),
    _q(
        "self-join",
        "Self join employee managers",
        "general",
        "Joins",
        "Join a table to itself using aliases. Top-level employees may have no manager.",
        "SELECT e.name AS employee, m.name AS manager\nFROM employees AS e\n"
        "LEFT JOIN employees AS m ON m.employee_id = e.manager_id;",
    ),
    _q(
        "group-by",
        "Aggregate sales per customer",
        "general",
        "Aggregates",
        "GROUP BY produces one row per customer. SUM ignores NULL amounts.",
        "SELECT customer_id, COUNT(*) AS order_count, SUM(total) AS sales\n"
        "FROM orders\nGROUP BY customer_id;",
    ),
    _q(
        "having",
        "Filter aggregated groups",
        "general",
        "Aggregates",
        "HAVING applies to groups after aggregation; WHERE applies before grouping.",
        "SELECT customer_id, COUNT(*) AS order_count\nFROM orders\n"
        "GROUP BY customer_id\nHAVING COUNT(*) >= 5;",
    ),
    _q(
        "conditional-aggregate",
        "Count paid and unpaid orders",
        "general",
        "Aggregates",
        "Conditional aggregation summarizes several groups in a single query.",
        "SELECT SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END) AS paid,\n"
        "       SUM(CASE WHEN status <> 'paid' OR status IS NULL THEN 1 ELSE 0 END) AS other\n"
        "FROM orders;",
    ),
    _q(
        "cte",
        "Readable common table expression",
        "general",
        "CTEs",
        "WITH names an intermediate result for a single statement.",
        "WITH totals AS (\n    SELECT customer_id, SUM(total) AS sales\n"
        "    FROM orders GROUP BY customer_id\n)\nSELECT * FROM totals WHERE sales > 1000;",
    ),
    _q(
        "recursive-cte",
        "Generate a short number series",
        "general",
        "CTEs",
        "Recursive CTEs need a terminating condition. This example generates 1 to 10.",
        "WITH RECURSIVE nums(n) AS (\n    SELECT 1\n    UNION ALL\n"
        "    SELECT n + 1 FROM nums WHERE n < 10\n)\nSELECT n FROM nums;",
    ),
    _q(
        "row-number",
        "Latest order per customer",
        "general",
        "Window functions",
        "ROW_NUMBER partitions by customer; the tie-breaker makes the latest choice deterministic.",
        "WITH ranked AS (\n    SELECT o.*, ROW_NUMBER() OVER (\n"
        "        PARTITION BY customer_id ORDER BY created_at DESC, order_id DESC\n"
        "    ) AS rn FROM orders AS o\n)\nSELECT * FROM ranked WHERE rn = 1;",
    ),
    _q(
        "running-total",
        "Running total per customer",
        "general",
        "Window functions",
        "An explicit ROWS frame accumulates ordered rows instead of grouping peers.",
        "SELECT customer_id, order_id, total,\n       SUM(total) OVER (PARTITION BY customer_id\n"
        "           ORDER BY created_at, order_id ROWS BETWEEN UNBOUNDED PRECEDING\n"
        "           AND CURRENT ROW) AS running_total\nFROM orders;",
    ),
    _q(
        "lag",
        "Compare an order to the previous order",
        "general",
        "Window functions",
        "LAG reads a preceding row in the same partition. First rows return NULL.",
        "SELECT customer_id, order_id, total,\n       LAG(total) OVER (PARTITION BY customer_id\n"
        "           ORDER BY created_at, order_id) AS previous_total\nFROM orders;",
    ),
    _q(
        "duplicates",
        "Find duplicate email addresses",
        "general",
        "Data quality",
        "Exclude NULL. Verify whether case or whitespace should be normalized before grouping.",
        "SELECT email, COUNT(*) AS occurrences\nFROM customers\nWHERE email IS NOT NULL\n"
        "GROUP BY email\nHAVING COUNT(*) > 1;",
    ),
    _q(
        "null-profile",
        "Profile missing values",
        "general",
        "Data quality",
        "COUNT(column) counts non-NULL values. The difference counts NULLs.",
        "SELECT COUNT(*) AS rows,\n       COUNT(*) - COUNT(email) AS missing_email,\n"
        "       COUNT(*) - COUNT(city) AS missing_city\nFROM customers;",
    ),
    _q(
        "orphans",
        "Find orphan foreign keys",
        "general",
        "Data quality",
        "Checks for non-NULL foreign keys without a matching parent; no rows are modified.",
        "SELECT o.order_id, o.customer_id\nFROM orders AS o\n"
        "WHERE o.customer_id IS NOT NULL AND NOT EXISTS (\n"
        "    SELECT 1 FROM customers AS c WHERE c.customer_id = o.customer_id\n);",
    ),
    _q(
        "empty-text",
        "Identify blank text values",
        "general",
        "Data quality",
        "NULL and an empty string are different. TRIM catches ordinary surrounding spaces.",
        "SELECT customer_id, email\nFROM customers\nWHERE email IS NULL OR TRIM(email) = '';",
    ),
    _q(
        "transaction",
        "Practice a rolled-back transaction",
        "general",
        "Transactions",
        "Only use in a disposable practice database; ROLLBACK cancels the demonstrated update.",
        "BEGIN;\nUPDATE orders SET status = 'review' WHERE order_id = 123;\n"
        "SELECT * FROM orders WHERE order_id = 123;\nROLLBACK;",
    ),
    _q(
        "sqlite-tables",
        "List SQLite tables and views",
        "sqlite",
        "Schema",
        "Inspect the SQLite schema catalog, excluding internal SQLite objects.",
        "SELECT type, name, sql\nFROM sqlite_schema\n"
        "WHERE type IN ('table', 'view') AND name NOT GLOB 'sqlite_*'\nORDER BY type, name;",
    ),
    _q(
        "sqlite-columns",
        "Inspect SQLite table columns",
        "sqlite",
        "Schema",
        "table_xinfo includes generated and hidden columns. Replace customers with your table.",
        "PRAGMA table_xinfo('customers');",
    ),
    _q(
        "sqlite-foreign-keys",
        "Inspect SQLite foreign keys",
        "sqlite",
        "Schema",
        "List the foreign key relationships for a named table.",
        "PRAGMA foreign_key_list('orders');",
    ),
    _q(
        "sqlite-indexes",
        "List SQLite indexes",
        "sqlite",
        "Schema",
        "List indexes and their origin/uniqueness for the chosen table.",
        "PRAGMA index_list('orders');",
    ),
    _q(
        "sqlite-fk-check",
        "Check SQLite foreign key violations",
        "sqlite",
        "Data quality",
        "Returns violating child rows when constraints are present; does not repair them.",
        "PRAGMA foreign_key_check;",
    ),
    _q(
        "sqlite-integrity",
        "Check SQLite database integrity",
        "sqlite",
        "Administration",
        "Checks structural consistency. May be expensive on large databases.",
        "PRAGMA integrity_check;",
    ),
    _q(
        "sqlite-explain",
        "Inspect a SQLite query plan",
        "sqlite",
        "Performance",
        "Look for SEARCH versus SCAN and index use; interpret with workload context.",
        "EXPLAIN QUERY PLAN\nSELECT * FROM orders WHERE customer_id = 42;",
    ),
    _q(
        "sqlite-version",
        "Check SQLite version",
        "sqlite",
        "Administration",
        "Reports the SQLite engine version for compatibility checks.",
        "SELECT sqlite_version();",
    ),
    _q(
        "sqlite-month",
        "Group SQLite orders by month",
        "sqlite",
        "Aggregates",
        "Assumes dates stored as ISO-format text or another recognized SQLite date value.",
        "SELECT strftime('%Y-%m', created_at) AS month, SUM(total) AS sales\n"
        "FROM orders GROUP BY month ORDER BY month;",
    ),
    _q(
        "pg-columns",
        "Inspect PostgreSQL columns",
        "postgresql",
        "Schema",
        "Information schema is privilege-sensitive. Inspect a chosen schema and table.",
        "SELECT column_name, data_type, is_nullable, column_default\n"
        "FROM information_schema.columns\nWHERE table_schema = 'public'\n"
        "  AND table_name = 'customers'\nORDER BY ordinal_position;",
    ),
    _q(
        "pg-indexes",
        "List PostgreSQL indexes",
        "postgresql",
        "Schema",
        "Show index creation definitions for tables in the public schema.",
        "SELECT tablename, indexname, indexdef\nFROM pg_indexes\n"
        "WHERE schemaname = 'public'\nORDER BY tablename, indexname;",
    ),
    _q(
        "pg-constraints",
        "Inspect PostgreSQL constraints",
        "postgresql",
        "Schema",
        "Inspect named constraints and their catalog definitions for public tables.",
        "SELECT c.relname AS table_name, k.conname, pg_get_constraintdef(k.oid) AS definition\n"
        "FROM pg_constraint AS k\nJOIN pg_class AS c ON c.oid = k.conrelid\n"
        "JOIN pg_namespace AS n ON n.oid = c.relnamespace\n"
        "WHERE n.nspname = 'public' ORDER BY c.relname, k.conname;",
    ),
    _q(
        "pg-explain",
        "Inspect a PostgreSQL query plan",
        "postgresql",
        "Performance",
        "Plain EXPLAIN estimates a plan without executing the query. ANALYZE executes it.",
        "EXPLAIN (COSTS, VERBOSE)\nSELECT * FROM public.orders WHERE customer_id = 42;",
    ),
    _q(
        "pg-table-size",
        "Show PostgreSQL table sizes",
        "postgresql",
        "Administration",
        "Total relation size includes indexes and TOAST. Sizes are not measured query performance.",
        "SELECT schemaname, relname, pg_size_pretty(pg_total_relation_size(relid)) AS total_size\n"
        "FROM pg_stat_user_tables\nORDER BY pg_total_relation_size(relid) DESC;",
    ),
    _q(
        "pg-activity",
        "Inspect PostgreSQL sessions",
        "postgresql",
        "Administration",
        "Metadata access depends on permissions. Query text is intentionally omitted.",
        "SELECT pid, usename, state, wait_event_type, wait_event\nFROM pg_stat_activity\n"
        "WHERE datname = current_database()\nORDER BY pid;",
    ),
    _q(
        "pg-month",
        "Group PostgreSQL orders by month",
        "postgresql",
        "Aggregates",
        "date_trunc truncates dates/timestamps. For timestamptz, grouping uses session time zone.",
        "SELECT date_trunc('month', created_at) AS month, SUM(total) AS sales\n"
        "FROM orders GROUP BY month ORDER BY month;",
    ),
    _q(
        "pg-series",
        "Generate PostgreSQL series",
        "postgresql",
        "CTEs",
        "generate_series produces a set of values. This generates a short integer series.",
        "SELECT n FROM generate_series(1, 10) AS g(n);",
    ),
    _q(
        "pg-json",
        "Extract a JSONB field",
        "postgresql",
        "Basics",
        "->> extracts a JSON field as text. Missing fields return NULL.",
        "SELECT event_id, payload ->> 'type' AS event_type\nFROM events;",
    ),
)
