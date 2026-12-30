import os

from google.adk.agents import Agent
from google.adk.sessions import InMemorySessionService
from toolbox_core import ToolboxSyncClient

from .datastore import search_datastore
from .search_agent import search_agent_tool

# Configure short-term session to use the in-memory service.
# InMemorySessionService keeps each conversation's messages and state in the
# memory of the adk web process. That is all this project needs: nothing has to
# be installed or configured, and sessions simply disappear when the server stops.
session_service = InMemorySessionService()

# Read the instructions from a file in the same
# directory as this agent.py file.
script_dir = os.path.dirname(os.path.abspath(__file__))
instruction_file_path = os.path.join(script_dir, "agent-prompt.txt")
with open(instruction_file_path, "r", encoding="utf-8") as f:
    instruction = f.read()

# Model selection: gemini-3.8-flash.
# The course lists three Gemini models to try: gemini-3.5-flash, gemini-3.8-flash
# and gemini-3.5-flash-lite. gemini-3.8-flash is the newest of the fast tiers and
# this agent's main job is to follow a prompt that routes every request to one of
# three tools while staying inside the "birds or the store" guardrail. The newer
# fast tier is the best fit for that kind of instruction following, and it keeps
# the low latency and low cost per request that a customer service chat needs.
# All three models support function calling and Google Search grounding, so the
# difference is reliability per request rather than capability: gemini-3.5-flash-lite
# is cheaper but more likely to pick the wrong tool, and gemini-3.5-flash is an
# older generation with no advantage here. Edit this line to compare the models.
model = "gemini-3.8-flash"

# Name of the SQL tool defined in tools.yaml and served by MCP Toolbox.
PRODUCT_PRICE_TOOL_NAME = "get-product-price"

# ToolboxSyncClient objects have to stay alive while their tools are used, because
# every tool call goes through the client's HTTP session. The client created below
# is kept here so it is never garbage collected.
_toolbox_clients = []


def load_product_price_tool():
    """Connects to the MCP Toolbox server and loads the product price tool.

    The SQL and the product_name parameter of the tool are defined in tools.yaml.
    The Toolbox server (started with --enable-api) runs the query against the
    Cloud SQL for MySQL database and returns the matching rows. The returned
    ToolboxSyncTool behaves like a Python function, so the agent can call it.

    Returns:
        The get-product-price tool, loaded from the Toolbox server.

    Raises:
        RuntimeError: If the Toolbox server cannot be reached or does not serve
            the tool. The message explains how to start the server.
    """
    # TOOLBOX_URL is the URL the Toolbox server prints when it starts. The default
    # is its address on this machine, without a trailing slash.
    toolbox_url = os.environ.get("TOOLBOX_URL", "http://127.0.0.1:5000").rstrip("/")
    print(f"Connecting to Toolbox at {toolbox_url}")

    db_client = ToolboxSyncClient(toolbox_url)
    _toolbox_clients.append(db_client)
    try:
        return db_client.load_tool(PRODUCT_PRICE_TOOL_NAME)
    except Exception as exc:
        raise RuntimeError(
            f"Could not load the '{PRODUCT_PRICE_TOOL_NAME}' tool from the MCP Toolbox "
            f"server at {toolbox_url}. Start it from the starter folder with "
            '"export $(grep -v \'^#\' ../.env | xargs)" and '
            '"toolbox --tools-file tools.yaml --enable-api", '
            "then set TOOLBOX_URL in .env to the URL it prints. "
            f"Original error: {exc}"
        ) from exc


# Set up the tools that we will be using for the root agent.
# The order follows the prompt: store documents first (the most common questions),
# then the product database, then the web search sub-agent.
tools = [
    search_datastore,  # Store hours, history and staff from the PDFs (datastore.py)
    load_product_price_tool(),  # Product prices from Cloud SQL through MCP Toolbox (tools.yaml)
    search_agent_tool,  # General bird questions with Grounding with Google Search (search_agent.py)
]

# Create our agent
root_agent = Agent(
    name="betty_bird_boutique_agent",
    description=(
        "Customer service agent for Betty's Bird Boutique. Answers questions about the "
        "shop's hours, history and staff from its documents, looks up product prices in "
        "the catalog, and answers general bird questions with a web search."
    ),
    instruction=instruction,
    model=model,
    tools=tools,
)
