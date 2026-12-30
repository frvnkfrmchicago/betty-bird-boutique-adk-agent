import os

from google.adk.agents import Agent
from google.adk.tools import google_search, AgentTool

# Definition of an agent tool that accesses Grounding with Google Search
#
# The root agent cannot call another agent directly, so the search agent below is
# wrapped in an AgentTool. The root agent then sees it as one more function tool
# (web_search_agent) and ADK runs the sub-agent behind the scenes. The sub-agent
# has its own model and prompt, as the course requires, because its job is
# different from the root agent's: search first, answer briefly, cite sources.

# Read the instructions from a file in the same
# directory as this file.
script_dir = os.path.dirname(os.path.abspath(__file__))
instruction_file_path = os.path.join(script_dir, "search-prompt.txt")
with open(instruction_file_path, "r", encoding="utf-8") as f:
    instruction = f.read()

# Model selection: gemini-3.8-flash.
# The search agent runs on every general bird question, so latency and cost per
# call matter more than deep reasoning, and Grounding with Google Search is
# supported by every Gemini model. Among the three models the course lists,
# gemini-3.8-flash is the newest fast tier and the most dependable at following
# the search prompt's multi step behavior (search before answering, keep the
# source links). gemini-3.5-flash-lite is cheaper but less consistent at that,
# and gemini-3.5-flash is an older generation with no advantage here.
model = "gemini-3.8-flash"

# Grounding with Google Search: the model runs a Google Search before answering
# and cites the pages it used. This is ADK's built-in tool, which needs nothing
# beyond the Gemini model on Vertex AI.
tools = [
    google_search,
]

search_agent = Agent(
    name="web_search_agent",
    description=(
        "Searches the web with Grounding with Google Search to answer general bird "
        "questions and questions that need current information, and returns the answer "
        "with its sources."
    ),
    instruction=instruction,
    model=model,
    tools=tools,
)

# Wrap the search agent in an AgentTool so the root agent can use it as a tool.
search_agent_tool = AgentTool(agent=search_agent)
