"""Amazon Neptune adapter — Bolt + IAM auth."""

from __future__ import annotations

from neo4j import GraphDatabase

from . import CypherAdapter, QueryResult


class NeptuneAdapter(CypherAdapter):

    def connect(self, host, port, auth, **options):
        uri = f"bolt://{host}:{port}"
        if auth.get("type") == "iam":
            from neptune_python_utils.neptune_auth_token import NeptuneAuthToken
            import boto3
            session = boto3.Session()
            creds = session.get_credentials()
            token = NeptuneAuthToken(creds, auth["region"], uri)
            self._driver = GraphDatabase.driver(
                uri, auth=token, encrypted=True, connection_timeout=5,
            )
        else:
            self._driver = GraphDatabase.driver(
                uri,
                auth=(auth.get("username", ""), auth.get("password", "")),
                connection_timeout=5,
            )
        self._driver.verify_connectivity()

    def execute(self, query):
        records, summary, keys = self._driver.execute_query(query)
        return QueryResult(
            columns=list(keys),
            rows=[[record[k] for k in keys] for record in records],
        )

    def get_version(self) -> str | None:
        try:
            result = self.execute(
                "CALL neptune.graph.summary() YIELD payload"
            )
            return result.rows[0][0].get("version") if result.rows else None
        except Exception:
            return None

    def close(self):
        self._driver.close()
