"""CLI integration tests using Typer CliRunner."""

from typer.testing import CliRunner
from src.main import app

runner = CliRunner()


def test_cli_help():
    res = runner.invoke(app, ["--help"])
    assert res.exit_code == 0
    assert "Legal Agreements Agent" in res.stdout
    assert "create" in res.stdout
    assert "sign" in res.stdout
    assert "verify" in res.stdout


def test_cli_init():
    res = runner.invoke(app, ["init"])
    assert res.exit_code == 0
    assert "Initialized" in res.stdout


def test_cli_list():
    res = runner.invoke(app, ["list"])
    assert res.exit_code == 0


def test_cli_create_and_analyze():
    # Create test agreement
    c_res = runner.invoke(app, ["create", "--type", "NDA", "--counterparty", "Pytest Corp", "--value", "0.0"])
    assert c_res.exit_code == 0
    assert "Successfully Drafted" in c_res.stdout

    # Extract ID from stdout
    import re
    match = re.search(r"Agreement ID:\s*(AGR-2026-\d+)", c_res.stdout)
    assert match is not None
    agr_id = match.group(1)

    # Analyze
    a_res = runner.invoke(app, ["analyze", "--id", agr_id])
    assert a_res.exit_code == 0
    assert "Legal Risk Evaluation" in a_res.stdout
    assert "Extracted Contract Clauses" in a_res.stdout


def test_cli_search():
    res = runner.invoke(app, ["search", "-q", "confidentiality"])
    assert res.exit_code == 0
