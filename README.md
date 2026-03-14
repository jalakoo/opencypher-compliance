# opencypher-compliance

Measure graph database compliance against the **openCypher 9** specification.

## Table of Contents

- [Installation](#installation)
- [Quickstart](#quickstart)
- [Configuration](#configuration)
- [Usage](#usage)
- [Adapters](#adapters)
- [HTML Report](#html-report)
- [Output Format](#output-format)
- [Development](#development)

## Installation

Install the core package with the adapter extra for your database:

```bash
pip install "opencypher-compliance[neo4j]"        # Neo4j, Memgraph, ArcadeDB
pip install "opencypher-compliance[falkordb]"     # FalkorDB
pip install "opencypher-compliance[neptune]"      # Amazon Neptune
pip install "opencypher-compliance[age]"          # Apache AGE
pip install "opencypher-compliance[nebula]"       # NebulaGraph
pip install "opencypher-compliance[all]"          # All adapters
```

> **Note:** The quotes around the package name are required in zsh (the default shell on macOS). Bash does not require them, but they work in both.

**From source:**

```bash
git clone https://github.com/<org>/opencypher-compliance.git
cd opencypher-compliance
pip install -e ".[all]"
```

The adapter extras install the required third-party driver for each database (e.g. `neo4j`, `falkordb`, `boto3`). The core package includes the adapter code but not the drivers — you'll get a `ModuleNotFoundError` at runtime if the driver isn't installed.

## Quickstart

```bash
# Test a local Neo4j
docker run -d -p 7687:7687 -e NEO4J_AUTH=neo4j/test neo4j:5
opencypher-compliance run -a neo4j --host localhost --port 7687 -u neo4j -p test

# Test FalkorDB
docker run -d -p 6379:6379 falkordb/falkordb
opencypher-compliance run -a falkordb --host localhost --port 6379
```

## Configuration

### Config file (config.yaml)

```yaml
database:
  name: "My Neo4j Instance"
  adapter: "neo4j"
  host: "localhost"
  port: 7687
  auth:
    username: "neo4j"
    password: "password"
  options:
    database_name: "neo4j"
  query_timeout: 10
  pre_run: "MATCH (n) DETACH DELETE n"
  post_run: "MATCH (n) DETACH DELETE n"
```

### Multi-database config

Use a `databases` list to configure multiple databases in one file (for `run-all -c`):

```yaml
databases:
  - name: "Neo4j"
    adapter: "neo4j"
    host: "localhost"
    port: 7687
    auth: { username: "neo4j", password: "password" }
  - name: "FalkorDB"
    adapter: "falkordb"
    host: "localhost"
    port: 6379
```

Each entry supports the same fields as the single-database `database:` block (`adapter`, `host`, `port`, `auth`, `options`, `query_timeout`, `pre_run`, `post_run`).

### Environment variables

```bash
export CYPHER_COMPLIANCE_ADAPTER="neo4j"
export CYPHER_COMPLIANCE_HOST="localhost"
export CYPHER_COMPLIANCE_PORT="7687"
export CYPHER_COMPLIANCE_USERNAME="neo4j"
export CYPHER_COMPLIANCE_PASSWORD="secret"
```

Precedence: CLI flags > environment variables > config.yaml

## Usage

### Run compliance tests

```bash
# Basic run with config file
opencypher-compliance run -c config.yaml

# Inline flags (no config file needed)
opencypher-compliance run -a neo4j --host localhost --port 7687 -u neo4j -p password

# Filter by type
opencypher-compliance run -c config.yaml --types function --format json

# Verbose output
opencypher-compliance run -c config.yaml --verbose

# Pipe JSON to jq
opencypher-compliance run -c config.yaml --quiet | jq '.results[] | select(.result=="fail")'

# Stop on first failure
opencypher-compliance run -c config.yaml --fail-fast
```

### List tests

```bash
opencypher-compliance list
opencypher-compliance list --types operator
```

### Validate catalog

```bash
opencypher-compliance validate
opencypher-compliance validate --catalog-dir ./my-custom-catalog/
```

### Run all databases at once

Define all your databases in a single config file:

```yaml
# databases.yaml
databases:
  - name: "Neo4j"
    adapter: "neo4j"
    host: "localhost"
    port: 7687
    auth: { username: "neo4j", password: "test" }
  - name: "FalkorDB"
    adapter: "falkordb"
    host: "localhost"
    port: 6379
  - name: "AGE"
    adapter: "age"
    host: "localhost"
    port: 5432
    auth: { username: "postgres", password: "postgres" }
    options: { graph_name: "compliance" }
```

Then run them all:

```bash
# Run all databases from a single config file
opencypher-compliance run-all -c databases.yaml

# With shared options
opencypher-compliance run-all -c databases.yaml --timeout 30 --types clause,function

# Custom output directory
opencypher-compliance run-all -c databases.yaml -o ./my-results
```

Alternatively, use a directory of individual config files:

```bash
opencypher-compliance run-all -d ./configs
```

Each database is run independently. If one is unreachable, the others still run. The exit code is 1 if any run failed.

### Generate HTML report

After running tests against one or more databases, generate a self-contained HTML report that compares results side by side:

```bash
# Run all, then generate report
opencypher-compliance run-all -d ./configs
opencypher-compliance report

# Or run individually
opencypher-compliance run -c neo4j.yaml
opencypher-compliance run -c falkordb.yaml
opencypher-compliance report

# Custom input/output paths, don't auto-open
opencypher-compliance report -i ./my-results -o ./reports --no-open

# Custom filename
opencypher-compliance report --filename neo4j-vs-falkordb.html
```

The report is a single HTML file with no external dependencies. It includes:
- **Dashboard cards** — per-database pass rate, version info, and bar charts
- **Type breakdown table** — pass counts by element type across databases, with expandable failure details
- **Comparison table** — every test element as a row, every database as a column, with pass/fail/error badges
- **Filters** — text search, type dropdown, and status dropdown
- **Sorting** — click column headers to sort
- **Error details** — hover over failed badges to see the error message

### Python API

```python
from opencypher_compliance import run_compliance

results = run_compliance(
    config={"database": {"adapter": "neo4j", "host": "localhost", "port": 7687,
                         "auth": {"username": "neo4j", "password": "test"}}},
)
print(f"Pass rate: {results['metadata']['pass_rate']}")
```

## Adapters

| Adapter | Database(s) | Install extra | Protocol |
|---------|------------|---------------|----------|
| `neo4j` | Neo4j, Memgraph, ArcadeDB | `[neo4j]` | Bolt |
| `falkordb` | FalkorDB | `[falkordb]` | Redis |
| `neptune` | Amazon Neptune | `[neptune]` | Bolt + IAM |
| `age` | Apache AGE | `[age]` | PostgreSQL |
| `nebula` | NebulaGraph | `[nebula]` | Thrift RPC |

Each adapter is a thin wrapper (~20 lines) around the database's official Python package.

## Output Format

### JSON

```json
{
  "metadata": {
    "database": "Neo4j Community 5.x",
    "adapter": "neo4j",
    "total_tests": 133,
    "passed": 129,
    "failed": 3,
    "errors": 1,
    "pass_rate": "96.99%"
  },
  "summary_by_type": {
    "clause": {"total": 18, "passed": 17, "failed": 1}
  },
  "results": [
    {"element": "MATCH", "type": "clause", "result": "pass", "duration_ms": 12}
  ]
}
```

### CSV

```csv
element,type,result,error,duration_ms
MATCH,clause,pass,,12
MANDATORY MATCH,clause,fail,"SyntaxError: MANDATORY is not supported",3
```

## Development

```bash
# Install in dev mode
pip install -e ".[dev]"

# Run tests
pytest -v

# Run specific test file
pytest tests/test_comparator.py -v
```

### Test catalog

The built-in catalog contains ~133 tests covering:
- 18 clauses (MATCH, CREATE, DELETE, MERGE, etc.)
- 25 operators (math, comparison, boolean, string, list)
- 76 functions (scalar, aggregate, list, math, string, temporal)
- 4 expressions (CASE, list comprehension, map projection)
- 10 data types (Boolean, Integer, Float, String, List, Map, etc.)

### Custom catalogs

Place YAML files in a directory and use `--catalog-dir`:

```bash
opencypher-compliance run -c config.yaml --catalog-dir ./my-catalog/
```

Each YAML file should follow the test definition schema:

```yaml
tests:
  - name: "My Test"
    type: "clause"
    query: "RETURN 1 AS x"
    expected_columns: ["x"]
    expected_rows: [[1]]
```
