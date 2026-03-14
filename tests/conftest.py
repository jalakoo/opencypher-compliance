"""Shared test fixtures."""

import pytest
from opencypher_compliance.adapters import CypherAdapter, QueryResult


class MockAdapter(CypherAdapter):
    """A mock adapter that returns configurable results for testing."""

    def __init__(self):
        self.connected = False
        self.closed = False
        self.executed_queries = []
        self.results = {}  # query -> QueryResult mapping
        self.errors = {}  # query -> Exception mapping
        self.cleanup_count = 0
        self._version = "MockDB/1.0"

    def connect(self, host, port, auth, **options):
        self.connected = True

    def execute(self, query):
        self.executed_queries.append(query)
        if query in self.errors:
            raise self.errors[query]
        return self.results.get(query, QueryResult())

    def close(self):
        self.closed = True

    def cleanup(self):
        self.cleanup_count += 1

    def get_version(self):
        return self._version


@pytest.fixture
def mock_adapter():
    return MockAdapter()


@pytest.fixture
def sample_config():
    return {
        "database": {
            "name": "Test DB",
            "adapter": "neo4j",
            "host": "localhost",
            "port": 7687,
            "auth": {"username": "neo4j", "password": "test"},
        }
    }
