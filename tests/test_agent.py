"""Tests for the root agent in starter/agent.py (rubric section: Root Agent).

The starter package is imported with a fake MCP Toolbox client, so the tests
never open a connection. The product price tool in these tests is the fake
tool that the fake Toolbox client hands out.
"""

import inspect
from pathlib import Path

import pytest
from google.adk.agents import Agent, BaseAgent
from google.adk.sessions import InMemorySessionService
from google.adk.tools import AgentTool

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "starter"
PROMPT_FILE = PACKAGE_DIR / "agent-prompt.txt"
TOOL_NAMES_IN_PROMPT = ("search_datastore", "get-product-price", "web_search_agent")


def test_root_agent_is_an_adk_agent_for_the_bird_shop(starter_package):
    root_agent = starter_package.agent.root_agent

    assert isinstance(root_agent, Agent)
    assert isinstance(root_agent, BaseAgent)
    assert root_agent.name == "betty_bird_boutique_agent"
    assert "Bird Boutique" in root_agent.description
    assert "customer service" in root_agent.description.lower()


def test_root_agent_uses_a_gemini_model_justified_by_a_comment(starter_package):
    agent_module = starter_package.agent

    assert agent_module.root_agent.model.startswith("gemini-")
    assert agent_module.root_agent.model == "gemini-3.8-flash"

    # The rubric wants a comment that justifies the model selection. Look at the
    # comment block directly above the line that defines the model.
    lines = inspect.getsource(agent_module).splitlines()
    model_index = next(i for i, line in enumerate(lines) if line.startswith('model = "gemini-'))
    comment_block = []
    for line in reversed(lines[:model_index]):
        if not line.startswith("#"):
            break
        comment_block.insert(0, line)
    justification = "\n".join(comment_block)
    assert "gemini-3.8-flash" in justification
    assert "gemini-3.5-flash" in justification  # compares the models the course lists
    assert any(word in justification.lower() for word in ("because", "best fit", "latency", "cost"))


def test_instruction_is_read_from_agent_prompt_file(starter_package):
    root_agent = starter_package.agent.root_agent

    assert root_agent.instruction == PROMPT_FILE.read_text(encoding="utf-8")
    assert root_agent.instruction.strip()


def test_prompt_defines_persona_guardrail_and_tool_guidance(starter_package):
    instruction = starter_package.agent.root_agent.instruction

    # Persona
    assert "You are Betty" in instruction
    # Guardrail: only birds or the store
    assert "only answer questions about birds or the store" in instruction
    # Tool guidelines: each tool is named and its purpose is explained
    for tool_name in TOOL_NAMES_IN_PROMPT:
        assert tool_name in instruction, tool_name
    datastore_guidelines = instruction.split("1. search_datastore")[1].split("2. get-product-price")[0]
    assert "opening hours" in datastore_guidelines
    price_guidelines = instruction.split("2. get-product-price")[1].split("3. web_search_agent")[0]
    assert "price" in price_guidelines.lower()
    search_guidelines = instruction.split("3. web_search_agent")[1].split("## Boundaries")[0]
    assert "current information" in search_guidelines
    # Boundaries
    assert "## Boundaries" in instruction
    assert "Stay on birds" in instruction


def test_root_agent_has_exactly_the_three_tools(starter_package):
    agent_module = starter_package.agent
    tools = agent_module.root_agent.tools

    assert len(tools) == 3
    datastore_tool, product_price_tool, search_agent_tool = tools

    # 1. The document tool is the function defined in datastore.py (ADK wraps it
    #    in a FunctionTool at run time).
    assert datastore_tool is agent_module.search_datastore
    assert datastore_tool is starter_package.datastore.search_datastore
    assert callable(datastore_tool)

    # 2. The product price tool is the one loaded from the Toolbox server.
    assert product_price_tool.__name__ == "get-product-price"
    assert fake_toolbox_loaded_price_tool(starter_package)

    # 3. The web search tool is the AgentTool that wraps the search agent.
    assert isinstance(search_agent_tool, AgentTool)
    assert search_agent_tool is agent_module.search_agent_tool
    assert search_agent_tool is starter_package.search_agent.search_agent_tool


def fake_toolbox_loaded_price_tool(starter_package):
    """Check that the fake Toolbox client served exactly the get-product-price tool."""
    loaded = [name for client in starter_package.agent._toolbox_clients for name in client.loaded_tools]
    return loaded == ["get-product-price"]


def test_session_service_is_an_in_memory_session_service(starter_package):
    agent_module = starter_package.agent

    assert isinstance(agent_module.session_service, InMemorySessionService)
    # Imported and instantiated in agent.py itself (rubric wording).
    source = inspect.getsource(agent_module)
    assert "from google.adk.sessions import InMemorySessionService" in source
    assert "session_service = InMemorySessionService()" in source


def test_toolbox_tool_is_loaded_through_toolbox_sync_client(starter_package, fake_toolbox, monkeypatch):
    monkeypatch.setenv("TOOLBOX_URL", "http://127.0.0.1:6000/")
    fake_toolbox.instances.clear()

    tool = starter_package.agent.load_product_price_tool()

    assert len(fake_toolbox.instances) == 1
    db_client = fake_toolbox.instances[0]
    # The URL comes from the environment, without a trailing slash.
    assert db_client.url == "http://127.0.0.1:6000"
    # The database tool is loaded with db_client.load_tool() by name.
    assert db_client.loaded_tools == ["get-product-price"]
    assert tool.__name__ == "get-product-price"


def test_toolbox_url_defaults_to_localhost_port_5000(starter_package, fake_toolbox, monkeypatch):
    monkeypatch.delenv("TOOLBOX_URL", raising=False)
    fake_toolbox.instances.clear()

    starter_package.agent.load_product_price_tool()

    assert fake_toolbox.instances[-1].url == "http://127.0.0.1:5000"


def test_agent_source_uses_the_toolbox_url_expression_from_the_rubric(starter_package):
    source = inspect.getsource(starter_package.agent)

    assert 'os.environ.get("TOOLBOX_URL", "http://127.0.0.1:5000")' in source
    assert "from toolbox_core import ToolboxSyncClient" in source
    assert "db_client = ToolboxSyncClient(toolbox_url)" in source
    assert "db_client.load_tool(" in source


def test_unreachable_toolbox_server_raises_a_helpful_error(starter_package, fake_toolbox):
    fake_toolbox.fail = True

    with pytest.raises(RuntimeError, match=r"toolbox --tools-file tools.yaml --enable-api"):
        starter_package.agent.load_product_price_tool()

    fake_toolbox.fail = False


def test_package_exports_root_agent_through_its_agent_module(starter_package):
    # The official __init__.py is "from . import agent"; adk web finds
    # starter.agent.root_agent through it. Keep it unchanged.
    init_source = (PACKAGE_DIR / "__init__.py").read_text(encoding="utf-8").strip()
    assert init_source == "from . import agent"
    assert starter_package.agent.root_agent is starter_package.agent.root_agent


def test_adk_agent_loader_finds_the_root_agent_like_adk_web_does(fake_toolbox):
    # adk web lists agents through AgentLoader. Run it the same way, with the
    # fake Toolbox in place, to prove the package is discovered as "starter".
    import sys

    from google.adk.cli.utils.agent_loader import AgentLoader

    for module_name in [name for name in sys.modules if name == "starter" or name.startswith("starter.")]:
        del sys.modules[module_name]
    try:
        loaded_agent = AgentLoader(agents_dir=str(PACKAGE_DIR.parent)).load_agent("starter")

        import starter  # the loader imported it into sys.modules

        assert loaded_agent is starter.agent.root_agent
        assert isinstance(loaded_agent, Agent)
    finally:
        for module_name in [name for name in sys.modules if name == "starter" or name.startswith("starter.")]:
            del sys.modules[module_name]


def test_no_todo_markers_are_left_in_the_agent_files():
    for file_name in ("agent.py", "datastore.py", "search_agent.py", "tools.yaml"):
        content = (PACKAGE_DIR / file_name).read_text(encoding="utf-8")
        assert "TODO" not in content, file_name
