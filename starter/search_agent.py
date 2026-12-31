import os

from google.adk.agents import Agent
from google.adk.tools import google_search, AgentTool
from google.genai import types

# Definition of an agent tool that accesses Grounding with Google Search
#
# The root agent cannot call another agent directly, so the search agent below is
# wrapped in an AgentTool. The root agent then sees it as one more function tool
# (web_search_agent) and ADK runs the sub-agent behind the scenes. The sub-agent
# has its own model and prompt, as the course requires, because its job is
# different from the root agent's: search first, answer briefly, cite sources.


def format_grounding_attribution(grounding_metadata) -> str:
    """Builds a readable attribution block from Gemini's Google Search grounding metadata.

    Gemini attaches grounded search queries and source chunks to
    ``llm_response.grounding_metadata`` rather than always printing raw URLs in
    the message body. Formatting them into text guarantees that both the
    ``web_search_agent`` tool response event in ``adk web`` and the root agent's
    reply show explicit grounding evidence and source attribution.
    """
    if grounding_metadata is None:
        return ""

    queries = [
        str(query).strip()
        for query in (getattr(grounding_metadata, "web_search_queries", None) or [])
        if str(query).strip()
    ]
    sources = []
    seen = set()
    for chunk in getattr(grounding_metadata, "grounding_chunks", None) or []:
        web = getattr(chunk, "web", None)
        if web is None:
            continue
        title = str(getattr(web, "title", "") or "").strip()
        uri = str(getattr(web, "uri", "") or "").strip()
        key = (title, uri)
        if (title or uri) and key not in seen:
            seen.add(key)
            if title and uri:
                sources.append(f"- {title} ({uri})")
            else:
                sources.append(f"- {title or uri}")

    if not queries and not sources:
        return ""

    lines = ["Grounded Google Search Evidence:"]
    if queries:
        lines.append("Search queries: " + "; ".join(queries))
    if sources:
        lines.append("Sources:")
        lines.extend(sources[:5])
    return "\n".join(lines)


def append_grounding_attribution(callback_context, llm_response):
    """Appends Google Search grounding queries and sources to final search responses."""
    del callback_context
    if llm_response is None or getattr(llm_response, "partial", False):
        return None
    attribution = format_grounding_attribution(getattr(llm_response, "grounding_metadata", None))
    if not attribution:
        return None
    content = getattr(llm_response, "content", None)
    parts = list(getattr(content, "parts", None) or []) if content is not None else []
    existing_text = "\n".join(
        getattr(part, "text", "") or "" for part in parts if not getattr(part, "thought", False)
    )
    if "Grounded Google Search Evidence:" in existing_text:
        return None
    parts.append(types.Part.from_text(text="\n\n" + attribution))
    llm_response.content = types.Content(
        role=getattr(content, "role", None) or "model",
        parts=parts,
    )
    return llm_response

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
    after_model_callback=append_grounding_attribution,
)

# Wrap the search agent in an AgentTool so the root agent can use it as a tool,
# and propagate grounding metadata up to the parent invocation context.
search_agent_tool = AgentTool(agent=search_agent)
search_agent_tool.propagate_grounding_metadata = True
