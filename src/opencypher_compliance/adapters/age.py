"""Apache AGE adapter — PostgreSQL extension, wraps Cypher in SQL."""

from __future__ import annotations

import age

from . import CypherAdapter, QueryResult


class AGEAdapter(CypherAdapter):

    def connect(self, host, port, auth, **options):
        self._conn = age.connect(
            graph=options["graph_name"],
            host=host,
            port=port,
            dbname=options.get("database_name", "postgres"),
            user=auth.get("username", ""),
            password=auth.get("password", ""),
        )

    def execute(self, query):
        cursor = self._conn.execCypher(query)
        rows = cursor.fetchall()
        columns = (
            [desc[0] for desc in cursor.description] if cursor.description else []
        )
        return QueryResult(
            columns=columns,
            rows=[list(row) for row in rows],
        )

    def get_version(self) -> str | None:
        try:
            import psycopg2
            conn = psycopg2.connect(
                host=self._conn.info.host,
                port=self._conn.info.port,
                dbname=self._conn.info.dbname,
                user=self._conn.info.user,
                password=self._conn.info.password,
            )
            cur = conn.cursor()
            cur.execute(
                "SELECT extversion FROM pg_extension WHERE extname = 'age'"
            )
            row = cur.fetchone()
            conn.close()
            return f"AGE/{row[0]}" if row else None
        except Exception:
            return None

    def close(self):
        self._conn.close()
