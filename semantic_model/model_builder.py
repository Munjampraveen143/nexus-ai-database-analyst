
import json
from collections import defaultdict, deque

from database.connection import get_engine
from database.schema_discovery import (
    get_tables,
    get_columns,
    get_relationships,
    get_primary_keys,
)


class SemanticModelBuilder:
    """
    Automatically builds a semantic model from SQL Server metadata.

    Features:
    - Table discovery
    - Column discovery
    - Primary key discovery
    - Foreign key discovery
    - Relationship graph
    - JOIN path discovery
    """

    def __init__(self):
        self.engine = get_engine()
        self.model = {}

    def build_model(self):
        """Build the complete database semantic model."""

        database_name = None

        with self.engine.connect() as connection:
            database_name = connection.exec_driver_sql(
                "SELECT DB_NAME()"
            ).scalar()

        tables = get_tables()
        primary_keys = get_primary_keys()
        relationships = get_relationships()

        table_catalog = {}

        for table in tables:
            schema = table["table_schema"]
            name = table["table_name"]
            full_name = f"{schema}.{name}"

            columns = get_columns(schema, name)

            table_catalog[full_name] = {
                "schema": schema,
                "table": name,
                "full_name": full_name,
                "columns": columns,
                "primary_keys": [
                    pk["column_name"]
                    for pk in primary_keys
                    if pk["table_schema"] == schema
                    and pk["table_name"] == name
                ]
            }

        relationship_catalog = []

        graph = defaultdict(list)

        for relation in relationships:
            source = (
                f'{relation["parent_schema"]}.'
                f'{relation["parent_table"]}'
            )

            target = (
                f'{relation["referenced_schema"]}.'
                f'{relation["referenced_table"]}'
            )

            edge = {
                "foreign_key": relation["foreign_key_name"],
                "source_table": source,
                "source_column": relation["parent_column"],
                "target_table": target,
                "target_column": relation["referenced_column"],
                "join_condition": (
                    f'{source}.{relation["parent_column"]} = '
                    f'{target}.{relation["referenced_column"]}'
                )
            }

            relationship_catalog.append(edge)

            graph[source].append({
                "table": target,
                "condition": edge["join_condition"]
            })

            graph[target].append({
                "table": source,
                "condition": edge["join_condition"]
            })

        self.model = {
            "success": True,
            "database": database_name,
            "total_tables": len(table_catalog),
            "total_relationships": len(relationship_catalog),
            "tables": table_catalog,
            "relationships": relationship_catalog,
            "graph": dict(graph)
        }

        return self.model

    def find_join_path(self, start_table, target_table):
        """
        Find the shortest relationship path between two tables
        using breadth-first search.
        """

        if not self.model:
            self.build_model()

        graph = self.model["graph"]

        if start_table not in self.model["tables"]:
            raise ValueError(f"Unknown table: {start_table}")

        if target_table not in self.model["tables"]:
            raise ValueError(f"Unknown table: {target_table}")

        if start_table == target_table:
            return []

        queue = deque([(start_table, [])])
        visited = {start_table}

        while queue:
            current, path = queue.popleft()

            for edge in graph.get(current, []):
                next_table = edge["table"]

                if next_table in visited:
                    continue

                next_path = path + [{
                    "from": current,
                    "to": next_table,
                    "join_condition": edge["condition"]
                }]

                if next_table == target_table:
                    return next_path

                visited.add(next_table)
                queue.append((next_table, next_path))

        return []

    def get_table_summary(self):
        """Return a compact summary of all tables."""

        if not self.model:
            self.build_model()

        summary = []

        for full_name, table in self.model["tables"].items():
            summary.append({
                "table": full_name,
                "columns": [
                    column["column_name"]
                    for column in table["columns"]
                ],
                "primary_keys": table["primary_keys"]
            })

        return summary

    def export_model(self):
        """Export the semantic model as JSON."""

        if not self.model:
            self.build_model()

        return json.dumps(
            self.model,
            indent=4,
            default=str
        )


if __name__ == "__main__":

    builder = SemanticModelBuilder()

    model = builder.build_model()

    print("\n========== SEMANTIC MODEL ==========")

    print(builder.export_model())

    print("\n========== JOIN PATH TEST ==========")

    path = builder.find_join_path(
        "dbo.Customers",
        "dbo.Products"
    )

    print(json.dumps(path, indent=4))

    print("\n========== TABLE SUMMARY ==========")

    print(json.dumps(
        builder.get_table_summary(),
        indent=4
    ))
