"""Tests for the MCP Database Toolbox configuration in starter/tools.yaml (rubric: Product database through MCP Toolbox)."""

import re
from pathlib import Path

import yaml

STARTER_DIR = Path(__file__).resolve().parents[1] / "starter"
TOOLS_YAML = STARTER_DIR / "tools.yaml"
BETTY_DB_SQL = STARTER_DIR / "docs" / "betty_db.sql"

# ${VAR} or ${VAR:default}: the notation MCP Toolbox uses for environment variables.
ENV_PLACEHOLDER = re.compile(r"^\$\{[A-Z][A-Z0-9_]*(?::[^}]*)?\}$")


def load_tools_config():
    return yaml.safe_load(TOOLS_YAML.read_text(encoding="utf-8"))


def test_tools_yaml_parses_and_defines_one_mysql_source_with_env_placeholders():
    config = load_tools_config()

    assert set(config) == {"sources", "tools"}
    assert len(config["sources"]) == 1
    source_name, source = next(iter(config["sources"].items()))
    # A clear, descriptive name that identifies the data source.
    assert re.search(r"betty|bird|boutique", source_name, re.IGNORECASE)
    assert source["kind"] == "mysql"
    # Host, port, user and password come from environment variables written as ${VAR}.
    for key in ("host", "port", "user", "password"):
        assert ENV_PLACEHOLDER.match(str(source[key])), f"{key} is {source[key]!r}"
    assert source["host"] == "${MYSQL_HOST}"
    assert source["user"] == "${MYSQL_USER}"
    assert source["password"] == "${MYSQL_PASSWORD}"
    assert source["port"].startswith("${MYSQL_PORT")


def test_get_product_price_tool_is_a_mysql_sql_tool_with_one_string_parameter():
    config = load_tools_config()
    tool = config["tools"]["get-product-price"]

    assert tool["kind"] == "mysql-sql"
    assert tool["source"] in config["sources"]
    # A clear description for querying product pricing.
    assert "price" in tool["description"].lower()
    # Exactly one parameter, of type string, with a name and a description.
    parameters = tool["parameters"]
    assert len(parameters) == 1
    assert parameters[0]["type"] == "string"
    assert "product" in parameters[0]["name"].lower()
    assert parameters[0]["description"].strip()


def test_get_product_price_statement_uses_like_with_wildcards_and_a_positional_parameter():
    config = load_tools_config()
    statement = config["tools"]["get-product-price"]["statement"]

    assert "products" in statement
    assert " LIKE " in statement.upper()
    assert "%" in statement  # wildcards
    assert statement.count("?") == 1  # one positional parameter
    assert "price" in statement.lower()


def test_tool_statement_matches_the_official_betty_db_schema():
    sql = BETTY_DB_SQL.read_text(encoding="utf-8").lower()

    assert "create database if not exists betty;" in sql
    assert "create table if not exists products" in sql
    assert "product_name" in sql and "price" in sql
    config = load_tools_config()
    source = next(iter(config["sources"].values()))
    assert source["database"] == "betty"
