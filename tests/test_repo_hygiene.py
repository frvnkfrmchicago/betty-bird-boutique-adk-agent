"""Repository checks: the environment file with secrets is ignored, and the documented files exist."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_gitignore_ignores_the_env_file_but_keeps_the_example():
    lines = [line.strip() for line in (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()]

    assert ".env" in lines
    assert ".env.*" in lines
    assert "!.env.example" in lines


def test_env_example_lists_every_variable_the_project_reads():
    example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    keys = {line.split("=", 1)[0] for line in example.splitlines() if line and not line.startswith("#")}

    for name in (
        "GOOGLE_GENAI_USE_VERTEXAI",
        "GOOGLE_CLOUD_PROJECT",
        "GOOGLE_CLOUD_LOCATION",
        "DATASTORE_PROJECT_ID",
        "DATASTORE_LOCATION",
        "DATASTORE_ENGINE_ID",
        "TOOLBOX_URL",
        "MYSQL_HOST",
        "MYSQL_PORT",
        "MYSQL_USER",
        "MYSQL_PASSWORD",
    ):
        assert name in keys, name
    assert "GOOGLE_APPLICATION_CREDENTIALS" in example  # documented, commented out


def test_official_starter_files_are_all_present():
    starter = PROJECT_ROOT / "starter"
    for relative in (
        "__init__.py",
        "agent.py",
        "agent-prompt.txt",
        "datastore.py",
        "search_agent.py",
        "search-prompt.txt",
        "tools.yaml",
        "requirements.txt",
        "docs/betty_db.sql",
        "docs/bettys-history.pdf",
        "docs/bettys-hours.pdf",
        "docs/bettys-staff.pdf",
    ):
        assert (starter / relative).is_file(), relative


def test_readme_has_the_required_sections():
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    for heading in (
        "## What the agent does",
        "## File map",
        "## Rubric checklist",
        "## How to run it in the VM Lab",
        "## Environment variables",
        "## Run the MCP Toolbox server",
        "## Run the unit tests",
        "## What can only be done in the lab",
    ):
        assert heading in readme, heading
