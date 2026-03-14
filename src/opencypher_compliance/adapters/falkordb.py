"""FalkorDB adapter — Redis protocol."""

from __future__ import annotations

from falkordb import FalkorDB

from . import CypherAdapter, QueryResult


class FalkorDBAdapter(CypherAdapter):

    def connect(self, host, port, auth, **options):
        self._db = FalkorDB(host=host, port=port)
        self._graph = self._db.select_graph(
            options.get("graph_name", "default")
        )

    def execute(self, query):
        result = self._graph.query(query)
        return QueryResult(
            columns=[h[1] for h in result.header],
            rows=[list(row) for row in result.result_set],
        )

    def get_version(self) -> str | None:
        try:
            import redis
            r = redis.Redis(host=self._db._host, port=self._db._port)
            info = r.info("server")
            return info.get("falkordb_version")
        except Exception:
            return None

    def close(self):
        pass  # FalkorDB client has no explicit close
