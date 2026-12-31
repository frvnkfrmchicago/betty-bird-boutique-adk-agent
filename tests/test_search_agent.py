"""Tests for the Grounding with Google Search tool in starter/search_agent.py (rubric: Grounding with Google Search)."""

import inspect
from pathlib import Path

from google.adk.agents import Agent
from google.adk.tools import AgentTool, google_search

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "starter"
SEARCH_PROMPT_FILE = PACKAGE_DIR / "search-prompt.txt"


def test_search_agent_is_an_adk_agent_with_the_google_search_tool(starter_package):
    search_agent = starter_package.search_agent.search_agent

    assert isinstance(search_agent, Agent)
    assert "search" in search_agent.name
    assert search_agent.description.strip()
    assert "search" in search_agent.description.lower()
    # google_search is imported from google.adk.tools and listed in the agent's tools.
    assert any(tool is google_search for tool in search_agent.tools)
    assert google_search.name == "google_search"
    source = inspect.getsource(starter_package.search_agent)
    assert "from google.adk.tools import google_search, AgentTool" in source


def test_search_agent_tool_is_an_agent_tool_wrapping_the_search_agent(starter_package):
    search_agent_module = starter_package.search_agent

    assert isinstance(search_agent_module.search_agent_tool, AgentTool)
    assert search_agent_module.search_agent_tool.agent is search_agent_module.search_agent
    assert search_agent_module.search_agent_tool.name == search_agent_module.search_agent.name
    assert "from google.adk.tools import" in inspect.getsource(search_agent_module)
    assert "AgentTool(agent=search_agent)" in inspect.getsource(search_agent_module)


def test_root_agent_includes_the_search_agent_tool(starter_package):
    agent_module = starter_package.agent
    agent_tools = [tool for tool in agent_module.root_agent.tools if isinstance(tool, AgentTool)]

    assert agent_tools == [agent_module.search_agent_tool]
    assert agent_tools[0].agent is starter_package.search_agent.search_agent


def test_search_agent_uses_a_gemini_model_justified_by_a_comment(starter_package):
    search_agent_module = starter_package.search_agent

    assert search_agent_module.search_agent.model.startswith("gemini-")
    lines = inspect.getsource(search_agent_module).splitlines()
    model_index = next(i for i, line in enumerate(lines) if line.startswith('model = "gemini-'))
    comment_block = []
    for line in reversed(lines[:model_index]):
        if not line.startswith("#"):
            break
        comment_block.insert(0, line)
    justification = "\n".join(comment_block)
    assert "gemini-3.8-flash" in justification
    assert any(word in justification.lower() for word in ("latency", "cost", "because"))


def test_search_agent_instruction_comes_from_search_prompt_file(starter_package):
    search_agent = starter_package.search_agent.search_agent

    assert search_agent.instruction == SEARCH_PROMPT_FILE.read_text(encoding="utf-8")
    assert "Google Search" in search_agent.instruction
    assert "google_search" in search_agent.instruction  # tells the model which tool to use
    assert "source" in search_agent.instruction.lower()  # asks for sources / attribution


def test_search_agent_has_its_own_model_and_prompt_separate_from_the_root_agent(starter_package):
    root_agent = starter_package.agent.root_agent
    search_agent = starter_package.search_agent.search_agent

    assert search_agent is not root_agent
    assert search_agent.instruction != root_agent.instruction
    assert search_agent.name != root_agent.name


def test_search_agent_formats_and_propagates_grounding_evidence(starter_package):
    from types import SimpleNamespace
    from google.genai import types

    mod = starter_package.search_agent
    assert mod.search_agent_tool.propagate_grounding_metadata is True
    assert mod.search_agent.after_model_callback is mod.append_grounding_attribution

    grounding = SimpleNamespace(
        web_search_queries=["budgie diet in captivity"],
        grounding_chunks=[
            SimpleNamespace(web=SimpleNamespace(title="Lafeber Vet - Budgerigar Care", uri="https://lafeber.com/vet/budgie")),
            SimpleNamespace(web=SimpleNamespace(title="RSPCA Budgie Diet", uri="https://www.rspca.org.uk/adviceandwelfare/pets/birds/budgies/diet")),
        ],
    )
    fake_response = SimpleNamespace(
        partial=False,
        grounding_metadata=grounding,
        content=types.Content(role="model", parts=[types.Part.from_text(text="Budgies eat seeds, pellets and fresh greens.")]),
    )
    updated = mod.append_grounding_attribution(None, fake_response)
    assert updated is fake_response
    combined = "\n".join(p.text or "" for p in updated.content.parts)
    assert "Grounded Google Search Evidence:" in combined
    assert "budgie diet in captivity" in combined
    assert "Lafeber Vet - Budgerigar Care (https://lafeber.com/vet/budgie)" in combined
