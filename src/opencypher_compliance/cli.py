"""CLI entry point using Typer."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import typer

from opencypher_compliance import __version__

app = typer.Typer(
    name="opencypher-compliance",
    help="Measure graph database compliance against the openCypher 9 specification.",
)


@app.command()
def run(
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="Path to config.yaml"),
    adapter: Optional[str] = typer.Option(None, "--adapter", "-a", help="Adapter name"),
    host: Optional[str] = typer.Option(None, "--host", help="Database host"),
    port: Optional[int] = typer.Option(None, "--port", help="Database port"),
    username: Optional[str] = typer.Option(None, "--username", "-u", help="Username"),
    password: Optional[str] = typer.Option(None, "--password", "-p", help="Password"),
    output_dir: str = typer.Option("./results", "--output", "-o", help="Output directory"),
    format: str = typer.Option("both", "--format", "-f", help="Output format: json, csv, or both"),
    catalog_dir: Optional[str] = typer.Option(None, "--catalog-dir", help="Path to test catalog directory"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Filter by tags (comma-separated)"),
    types: Optional[str] = typer.Option(None, "--types", help="Filter by element type (comma-separated)"),
    timeout: Optional[int] = typer.Option(None, "--timeout", help="Per-query timeout in seconds"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show each test as it runs"),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="JSON results to stdout only"),
    fail_fast: bool = typer.Option(False, "--fail-fast", help="Stop on first failure"),
):
    """Execute compliance tests against a target database."""
    from opencypher_compliance.runner import run_compliance
    from opencypher_compliance.output import format_json, write_output

    cli_overrides = {}
    if adapter:
        cli_overrides["adapter"] = adapter
    if host:
        cli_overrides["host"] = host
    if port:
        cli_overrides["port"] = port
    if username:
        cli_overrides["username"] = username
    if password:
        cli_overrides["password"] = password
    if timeout:
        cli_overrides["timeout"] = timeout

    tag_list = [t.strip() for t in tags.split(",")] if tags else None
    type_list = [t.strip() for t in types.split(",")] if types else None

    try:
        results = run_compliance(
            config_path=str(config) if config else None,
            catalog_dir=catalog_dir,
            tags=tag_list,
            types=type_list,
            verbose=verbose and not quiet,
            fail_fast=fail_fast,
            cli_overrides=cli_overrides,
        )
    except Exception as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(code=1)

    if quiet:
        typer.echo(format_json(results))
    else:
        files = write_output(results, output_dir=output_dir, format=format)
        if not verbose:
            from opencypher_compliance.output import format_console
            typer.echo(format_console(results), err=True)
        typer.echo("\nOutput written to:", err=True)
        for f in files:
            typer.echo(f"  {f}", err=True)


@app.command("list")
def list_tests(
    catalog_dir: Optional[str] = typer.Option(None, "--catalog-dir", help="Path to test catalog directory"),
    types: Optional[str] = typer.Option(None, "--types", help="Filter by element type (comma-separated)"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Filter by tags (comma-separated)"),
):
    """List all tests in the catalog without executing them."""
    from opencypher_compliance.catalog import load_catalog

    tests = load_catalog(catalog_dir)

    if types:
        type_list = [t.strip() for t in types.split(",")]
        tests = [t for t in tests if t["type"] in type_list]

    if tags:
        tag_list = [t.strip() for t in tags.split(",")]
        tests = [t for t in tests if any(tag in t.get("tags", []) for tag in tag_list)]

    # Count by type
    type_counts: dict[str, int] = {}
    for t in tests:
        type_counts[t["type"]] = type_counts.get(t["type"], 0) + 1

    typer.echo(f"Catalog: {len(tests)} tests")
    for type_name, count in sorted(type_counts.items()):
        typer.echo(f"  {type_name}: {count}")
    typer.echo("")

    for t in tests:
        desc = t.get("description", "")
        line = f"  [{t['type']}] {t['name']}"
        if desc:
            line += f" — {desc}"
        typer.echo(line)


@app.command()
def validate(
    catalog_dir: Optional[str] = typer.Option(None, "--catalog-dir", help="Path to test catalog directory"),
):
    """Validate the test catalog YAML files for correctness."""
    from opencypher_compliance.catalog import load_catalog, validate_catalog

    try:
        tests = load_catalog(catalog_dir)
    except Exception as e:
        typer.echo(f"Error loading catalog: {e}", err=True)
        raise typer.Exit(code=1)

    errors = validate_catalog(tests)

    if errors:
        typer.echo(f"Validation failed with {len(errors)} error(s):", err=True)
        for err in errors:
            typer.echo(f"  - {err}", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"Catalog valid: {len(tests)} tests across {len(set(t['type'] for t in tests))} types")


@app.command("run-all")
def run_all(
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="Config file with a 'databases' list"),
    config_dir: Optional[str] = typer.Option(None, "--config-dir", "-d", help="Directory containing config YAML files"),
    output_dir: str = typer.Option("./results", "--output", "-o", help="Output directory"),
    format: str = typer.Option("both", "--format", "-f", help="Output format: json, csv, or both"),
    catalog_dir: Optional[str] = typer.Option(None, "--catalog-dir", help="Path to test catalog directory"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Filter by tags (comma-separated)"),
    types: Optional[str] = typer.Option(None, "--types", help="Filter by element type (comma-separated)"),
    timeout: Optional[int] = typer.Option(None, "--timeout", help="Per-query timeout in seconds"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show each test as it runs"),
    fail_fast: bool = typer.Option(False, "--fail-fast", help="Stop on first failure"),
):
    """Run compliance tests for multiple databases.

    Supply either a single config file with a 'databases' list (-c) or a
    directory of individual config files (-d). If neither is given, looks
    for a directory at ./configs.
    """
    from opencypher_compliance.config import load_multi_config
    from opencypher_compliance.runner import run_compliance
    from opencypher_compliance.output import format_console, write_output

    # Build list of (label, config_dict) pairs
    run_items: list[tuple[str, dict]] = []

    if config:
        # Single file with databases list
        try:
            multi = load_multi_config(str(config))
        except Exception as e:
            typer.echo(f"Error: {e}", err=True)
            raise typer.Exit(code=1)
        for cfg in multi:
            run_items.append((cfg["database"].get("name", "unknown"), cfg))
    else:
        # Directory of config files
        dir_path = Path(config_dir) if config_dir else Path("./configs")
        if not dir_path.is_dir():
            typer.echo(f"Config directory not found: {dir_path}", err=True)
            raise typer.Exit(code=1)
        config_files = sorted(dir_path.glob("*.yaml")) + sorted(dir_path.glob("*.yml"))
        if not config_files:
            typer.echo(f"No YAML config files found in {dir_path}", err=True)
            raise typer.Exit(code=1)
        for f in config_files:
            run_items.append((f.name, {"_config_path": str(f)}))

    tag_list = [t.strip() for t in tags.split(",")] if tags else None
    type_list = [t.strip() for t in types.split(",")] if types else None

    passed_count = 0
    failed_count = 0

    for label, cfg in run_items:
        typer.echo(f"\n{'='*60}", err=True)
        typer.echo(f"Running: {label}", err=True)
        typer.echo(f"{'='*60}", err=True)

        cli_overrides = {}
        if timeout:
            cli_overrides["timeout"] = timeout

        try:
            if "_config_path" in cfg:
                results = run_compliance(
                    config_path=cfg["_config_path"],
                    catalog_dir=catalog_dir,
                    tags=tag_list,
                    types=type_list,
                    verbose=verbose,
                    fail_fast=fail_fast,
                    cli_overrides=cli_overrides,
                )
            else:
                results = run_compliance(
                    config=cfg,
                    catalog_dir=catalog_dir,
                    tags=tag_list,
                    types=type_list,
                    verbose=verbose,
                    fail_fast=fail_fast,
                    cli_overrides=cli_overrides,
                )
        except Exception as e:
            typer.echo(f"Error running {label}: {e}", err=True)
            failed_count += 1
            continue

        files = write_output(results, output_dir=output_dir, format=format)
        if not verbose:
            typer.echo(format_console(results), err=True)
        typer.echo("Output written to:", err=True)
        for f in files:
            typer.echo(f"  {f}", err=True)
        passed_count += 1

    typer.echo(f"\n{'='*60}", err=True)
    typer.echo(f"Completed: {passed_count} succeeded, {failed_count} failed out of {len(run_items)} databases", err=True)

    if failed_count > 0:
        raise typer.Exit(code=1)


@app.command()
def report(
    input_dir: str = typer.Option("./results", "--input", "-i", help="Directory containing JSON result files"),
    output_dir: str = typer.Option("./results", "--output", "-o", help="Directory to write the HTML report"),
    filename: str = typer.Option("report.html", "--filename", help="Output filename"),
    no_open: bool = typer.Option(False, "--no-open", help="Do not open the report in a browser"),
):
    """Generate a self-contained HTML report from JSON result files."""
    from opencypher_compliance.report import load_results_from_dir, write_report

    results = load_results_from_dir(input_dir)
    if not results:
        typer.echo(f"No valid JSON result files found in {input_dir}", err=True)
        raise typer.Exit(code=1)

    report_path = write_report(results, output_dir=output_dir, filename=filename)
    typer.echo(f"Report written to {report_path}")

    if not no_open:
        import webbrowser
        webbrowser.open(report_path.resolve().as_uri())


def version_callback(value: bool):
    if value:
        typer.echo(f"opencypher-compliance v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", callback=version_callback, is_eager=True),
):
    """Measure graph database compliance against the openCypher 9 specification."""
    pass
