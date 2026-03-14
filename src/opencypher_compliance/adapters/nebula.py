"""NebulaGraph adapter — Thrift RPC with auto schema creation."""

from __future__ import annotations

import re
import time

from nebula3.gclient.net import ConnectionPool
from nebula3.Config import Config

from . import CypherAdapter, QueryResult


class NebulaAdapter(CypherAdapter):

    def connect(self, host, port, auth, **options):
        config = Config()
        self._pool = ConnectionPool()
        self._pool.init([(host, port)], config)
        self._session = self._pool.get_session(
            auth.get("username", "root"), auth.get("password", "nebula")
        )
        self._tags = []
        space = options.get("space")
        if space:
            self._session.execute(
                f"CREATE SPACE IF NOT EXISTS {space}"
                f"(vid_type=FIXED_STRING(64), partition_num=1, replica_factor=1)"
            )
            time.sleep(10)
            self._session.execute(f"USE {space}")

    @staticmethod
    def extract_schema_from_catalog(tests: list[dict]) -> dict:
        """Scan test entries to extract labels, edge types, and properties.

        Returns:
            {"tags": {"Person": {"name", "age"}, ...},
             "edges": {"KNOWS": set(), ...}}
        """
        tags: dict[str, set[str]] = {}
        edges: dict[str, set[str]] = {}

        node_pattern = re.compile(r"\(:(\w+)\s*(?:\{([^}]*)\})?")
        edge_pattern = re.compile(r"\[:(\w+)\s*(?:\{([^}]*)\})?")
        prop_pattern = re.compile(r"(\w+)\s*:")

        for test in tests:
            queries = test.get("setup", []) + [test.get("query", "")]
            for q in queries:
                for match in node_pattern.finditer(q):
                    label = match.group(1)
                    if label not in tags:
                        tags[label] = set()
                    if match.group(2):
                        for prop in prop_pattern.findall(match.group(2)):
                            tags[label].add(prop)
                for match in edge_pattern.finditer(q):
                    etype = match.group(1)
                    if etype not in edges:
                        edges[etype] = set()
                    if match.group(2):
                        for prop in prop_pattern.findall(match.group(2)):
                            edges[etype].add(prop)

        return {"tags": tags, "edges": edges}

    def create_schema(self, schema: dict):
        """Pre-create TAGs and EDGE TYPEs with all properties typed as string."""
        self._tags = list(schema.get("tags", {}).keys())
        for tag, props in schema.get("tags", {}).items():
            if props:
                prop_defs = ", ".join(f"`{p}` string NULL" for p in props)
                self._session.execute(
                    f"CREATE TAG IF NOT EXISTS `{tag}`({prop_defs})"
                )
            else:
                self._session.execute(
                    f"CREATE TAG IF NOT EXISTS `{tag}`()"
                )
        for edge, props in schema.get("edges", {}).items():
            if props:
                prop_defs = ", ".join(f"`{p}` string NULL" for p in props)
                self._session.execute(
                    f"CREATE EDGE IF NOT EXISTS `{edge}`({prop_defs})"
                )
            else:
                self._session.execute(
                    f"CREATE EDGE IF NOT EXISTS `{edge}`()"
                )
        time.sleep(10)

    def cleanup(self):
        """NebulaGraph doesn't support DETACH DELETE. Use LOOKUP + DELETE VERTEX."""
        for tag in self._tags:
            self._session.execute(
                f"LOOKUP ON `{tag}` YIELD id(vertex) AS id | DELETE VERTEX $-.id"
            )

    def execute(self, query):
        result = self._session.execute(query)
        if not result.is_succeeded():
            raise RuntimeError(result.error_msg())
        columns = result.keys()
        rows = []
        for i in range(result.row_size()):
            row = [result.row_values(i)[j].cast() for j in range(len(columns))]
            rows.append(row)
        return QueryResult(columns=columns, rows=rows)

    def get_version(self) -> str | None:
        try:
            result = self._session.execute("SHOW HOSTS")
            if result.is_succeeded() and result.row_size() > 0:
                cols = result.keys()
                ver_idx = cols.index("Version") if "Version" in cols else -1
                if ver_idx >= 0:
                    return f"NebulaGraph/{result.row_values(0)[ver_idx].cast()}"
            return None
        except Exception:
            return None

    def close(self):
        self._session.release()
        self._pool.close()
