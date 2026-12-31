# Betty's Bird Boutique Customer Service Agent

Course 3 project of Udacity's Google Agentic AI Engineer Nanodegree (nd906), built on the
official starter files: a customer service agent for a bird shop, built with Google's Agent
Development Kit (ADK) on Vertex AI. The agent answers questions about the store and about
birds with three tools, and it never takes orders:

1. **Product prices** from a Cloud SQL for MySQL database, through Google's MCP Database
   Toolbox (tool `get-product-price`, defined in `starter/tools.yaml`).
2. **Store information** (hours, history, staff) from the shop's PDF documents in a Vertex AI
   Search datastore (tool `search_datastore`, defined in `starter/datastore.py`).
3. **General bird questions** through Grounding with Google Search (`web_search_agent`, a
   Gemini sub-agent wrapped in an `AgentTool`, defined in `starter/search_agent.py`).

**Verification status.** All 41 unit tests in `tests/` pass, and all three tools have been
verified end to end inside a single continuous `adk web` conversation
(session `d4eb52ad-f690-423e-ae36-960d28a3ee7d`, events `#1` through `#24`) against live
Vertex AI (`gemini-3.8-flash`), Vertex AI Search (`CHUNKS` mode over the three official store
PDFs with layout-based chunking enabled), Grounding with Google Search (with explicit grounded
search queries and cited web sources), and Cloud SQL for MySQL 8.0 through MCP Database
Toolbox v1.21.0 (`--enable-api`). All conversation and tool request/response screenshots are
included in `screenshots/`.

## What the agent does

The root agent (`starter/agent.py`, `root_agent`, named `betty_bird_boutique_agent`) plays
Betty, the shop's customer service agent. Its prompt (`starter/agent-prompt.txt`) gives it a
persona, a guardrail ("only answer questions about birds or the store") and explicit rules for
picking one of its three tools:

| The customer asks... | The agent calls... | Which uses... |
| --- | --- | --- |
| "When are you open on Thursday?", "Who is Betty?" | `search_datastore` | Vertex AI Search over `bettys-hours.pdf`, `bettys-history.pdf`, `bettys-staff.pdf` |
| "How much is the Bird Feeder?", "Can I buy that from you?" | `get-product-price` | MCP Toolbox running a `LIKE ... ?` query on the MySQL table `products` |
| "What kind of bird did she own?", "What do they eat?" | `web_search_agent` | A Gemini sub-agent with Grounding with Google Search |

Conversations are kept in memory by an `InMemorySessionService`, which is what the `adk web`
previewer needs for a single session.

## File map

```
course3-bird-boutique/              this folder = the lab's "project" folder (run adk web here)
|-- .env.example                    every variable the agent reads; copy to .env and fill in
|-- .gitignore                      ignores .env, .venv, __pycache__, .adk
|-- README.md                       this file
|-- STARTER-README.md               Udacity's own project README, kept unchanged for reference
|-- LICENSE-Udacity-content.md      license of Udacity's starter files and docs
|-- requirements-dev.txt            pytest and pyyaml, used only by the unit tests
|-- pytest.ini                      pytest configuration (tests live in tests/)
|-- starter/                        the ADK app package: submit this folder in the classroom
|   |-- __init__.py                 official file, unchanged ("from . import agent")
|   |-- agent.py                    root agent, session service, model, Toolbox tool loading
|   |-- agent-prompt.txt            persona, guardrail, tool guidelines, boundaries
|   |-- datastore.py                search() against Vertex AI Search + the search_datastore tool
|   |-- search_agent.py             Gemini sub-agent with google_search + its AgentTool
|   |-- search-prompt.txt           the search agent's prompt
|   |-- tools.yaml                  MCP Toolbox: MySQL source and the get-product-price tool
|   |-- requirements.txt            official file, unchanged (installed in the VM Lab already)
|   `-- docs/                       official betty_db.sql and the three store PDFs
`-- tests/                          unit tests with fakes (no network, no credentials)
    |-- conftest.py                 fake Toolbox client + fresh import of the starter package
    |-- test_agent.py               root agent, prompt, tools, session service, Toolbox loading
    |-- test_datastore.py           search(), request contents, result formatting, tool function
    |-- test_search_agent.py        search agent, google_search tool, AgentTool wrapper
    |-- test_tools_yaml.py          MySQL source, get-product-price tool, schema match
    `-- test_repo_hygiene.py        .gitignore, .env.example, required files, README sections
```

## Rubric checklist

Where each Project Rubric item is satisfied. Items marked **lab only** need the live GCP
services and are described in the last section.

### Root Agent

| Rubric item | Where |
| --- | --- |
| An `Agent` object is created in `agent.py` | `starter/agent.py`: `root_agent = Agent(...)` |
| `name` and `description` suitable for a bird shop customer service agent | `name="betty_bird_boutique_agent"` and the description next to it |
| `instruction` reads from `agent-prompt.txt` | `agent.py`: opens `agent-prompt.txt` next to the file and passes `instruction=instruction` |
| All required tools (database, datastore search, web search) | `agent.py`: `tools = [search_datastore, load_product_price_tool(), search_agent_tool]` |
| `InMemorySessionService` imported and instantiated in `agent.py` | `from google.adk.sessions import InMemorySessionService` and `session_service = InMemorySessionService()` |
| A Gemini model is specified | `model = "gemini-3.8-flash"` |
| A comment justifies the model selection | the comment block right above `model =` (compares gemini-3.5-flash, gemini-3.8-flash and gemini-3.5-flash-lite) |
| `agent-prompt.txt` defines a clear persona | first paragraph ("You are Betty...") |
| Explicit guidelines for when and how to use each tool | `agent-prompt.txt`, section "When to use each tool" (three numbered tools) |
| Clear boundaries: bird-related topics and the store | "Guardrail: only answer questions about birds or the store" and the "Boundaries" section |
| Screenshots with session IDs, all three tools in one conversation, detailed request/response | `screenshots/00a..06_*.png` (single session `d4eb52ad-f690-423e-ae36-960d28a3ee7d`, events `#1`–`#24`) |

### Product database through MCP Toolbox

| Rubric item | Where |
| --- | --- |
| `tools.yaml` source with a clear, descriptive name | `betty_bird_boutique_db` |
| `kind: mysql` with `${VAR}` for host, port, user and password | `starter/tools.yaml`, `sources` (`${MYSQL_PORT:3306}` means "use MYSQL_PORT or 3306") |
| Tool with a name, `kind: mysql-sql`, description for product pricing | `get-product-price` |
| One string parameter with name and description | `product_name` (type `string`) |
| `LIKE` with wildcards and a positional `?` on the `products` table | `WHERE product_name LIKE CONCAT('%', ?, '%')` |
| `ToolboxSyncClient` imported from `toolbox_core` | `from toolbox_core import ToolboxSyncClient` |
| `os.environ.get("TOOLBOX_URL", "http://127.0.0.1:5000")`, no trailing slash | `load_product_price_tool()` in `agent.py` (also strips a trailing slash if the URL in `.env` has one) |
| `ToolboxSyncClient` created with the URL | `db_client = ToolboxSyncClient(toolbox_url)` |
| `db_client.load_tool()` and included in the agent's tools | `return db_client.load_tool(PRODUCT_PRICE_TOOL_NAME)`, placed in `tools` |
| Screenshots of database tool usage, including a not-found case | `screenshots/04_db_price_found_tool_*.png` (`Millet` $8.00, `Bird Seed Mix` $15.99) and `screenshots/05_db_price_not_found_tool_*.png` (`live mealworms` -> `null`) |

### Search Tools (Vertex AI Search)

| Rubric item | Where |
| --- | --- |
| `datastore.py` uses the discoveryengine library | `from google.cloud import discoveryengine_v1 as discoveryengine`; `SearchServiceClient`, `SearchRequest` and its nested specs |
| Classes from `discoveryengine_v1` (or the alternative documented) | The typed v1 classes are used. The header comment explains the choice versus the dict form used in the lesson |
| Google sample attribution and explained choices | header comment of `datastore.py` (sample link, typed request, client options, CHUNKS mode) |
| `SearchRequest` with serving config, query and content search spec | `search()` in `datastore.py` |
| Other search specification parameters | `page_size`, `query_expansion_spec` (AUTO), `spell_correction_spec` (AUTO), `extractive_content_spec` |
| Results converted to a list of strings with iteration and content extraction | `format_search_results()` and `_extract_passage_and_source()` |
| Separate tool function that calls `search()` and returns processed results | `search_datastore()` |
| Tool definition uses a docstring | the docstring of `search_datastore()` (ADK shows it to the model) |
| Project ID, engine ID and location from environment variables with defaults | `_datastore_config_from_env()`: `DATASTORE_PROJECT_ID` (falls back to `GOOGLE_CLOUD_PROJECT`), `DATASTORE_ENGINE_ID`, `DATASTORE_LOCATION` (default `global`) |
| `agent.py` imports the tool and includes it in the root agent's tools | `from .datastore import search_datastore` and the `tools` list |
| Tool defined in the same file as `search()` | both in `starter/datastore.py` |
| Screenshots of datastore tool calls with request and response | `screenshots/01_datastore_hours_tool_*.png` (`bettys-hours.pdf` passage) and `screenshots/02_datastore_betty_tool_*.png` (`bettys-history.pdf` passage) |

### Grounding with Google Search

| Rubric item | Where |
| --- | --- |
| `search_agent.py` creates an `Agent` with name and description for search | `search_agent = Agent(name="web_search_agent", ...)` |
| The agent includes `google_search` from `google.adk.tools` | `from google.adk.tools import google_search, AgentTool`; `tools = [google_search]` |
| `AgentTool` wrapper around the search agent | `search_agent_tool = AgentTool(agent=search_agent)` |
| Root agent imports and includes the search agent tool | `from .search_agent import search_agent_tool` and the `tools` list |
| Current Gemini model with comments explaining the choice | `model = "gemini-3.8-flash"` and the comment block above it (latency, cost, search behavior) |
| `search-prompt.txt` fits the search role | search first, answer briefly, list sources, stay on birds |
| Screenshots showing web search answers with attribution | `screenshots/03_web_search_diet_tool_*.png` (`web_search_agent` grounded queries, URLs, and clickable source links) |

### General coding best practices

| Rubric item | Where |
| --- | --- |
| Tools in separate files, imported into `agent.py` | `datastore.py`, `search_agent.py`, `tools.yaml` imported or loaded in `agent.py` |
| Helper functions co-located with the tools that use them | `format_search_results` and helpers in `datastore.py`; `load_product_price_tool` in `agent.py` |
| Descriptive `snake_case` names | `search_datastore`, `load_product_price_tool`, `format_search_results`, `product_name` |
| Comments and docstrings | module comments, function docstrings, inline comments in every file |

## How to run it in the VM Lab

The starter files must live in the lab's `project/starter` folder, with `.env` one level
above (in `project/`). This repository has the same layout: `starter/` is the package and the
repository root plays the role of `project/`.

1. **Put the files in place.** Copy this repository's `starter/` folder over the lab's
   `project/starter/` (the classroom's starter has the same files with TODO markers), or clone
   the repository and use it as the project folder.
2. **Create the `.env` file.** In the project folder, copy `.env.example` to `.env` and fill
   in the values listed under [Environment variables](#environment-variables).
3. **Install the dependencies** (already installed in the VM Lab):
   `pip install -r starter/requirements.txt`
4. **Log in** as the ADK Setup and Deployment Guide describes:
   `gcloud auth application-default login --no-launch-browser`
5. **Start the MCP Toolbox server** in its own terminal (see
   [Run the MCP Toolbox server](#run-the-mcp-toolbox-server)), and leave it running.
6. **Start the previewer** from the project folder, in a second terminal:
   ```bash
   adk web
   ```
   In the previewer's dropdown choose the agent named **`starter`**.
7. **Open the previewer in your browser.** On your own machine it is `http://127.0.0.1:8000`.
   In the VM Lab that address points at the lab itself, so in a third VS Code terminal print
   the lab's address:
   ```bash
   echo "$VSCODE_PROXY_URI" | sed 's/{{port}}/8000/'
   ```
   It prints something like `https://vocproxy-2-23.us-west-2.vocareum.com/proxy/8000/`. Open
   that address in a new browser tab with `dev-ui/` added at the end.
8. **Have the assessment conversation** described in the last section and take the
   screenshots.

If the agent does not appear in the dropdown, check the `adk web` terminal. The most common
cause is the Toolbox server not running: `agent.py` stops with a message that says how to
start it, because the product price tool is loaded when the agent is imported.

## Environment variables

All variables are read from `.env` in the project folder (`adk web` loads it automatically;
the Toolbox server needs them exported, see the next section). `.env.example` lists them all.

| Variable | Value | Used by |
| --- | --- | --- |
| `GOOGLE_GENAI_USE_VERTEXAI` | `TRUE`, so Gemini is called through Vertex AI | ADK |
| `GOOGLE_CLOUD_PROJECT` | Your Google Cloud project ID | ADK, and the fallback for `DATASTORE_PROJECT_ID` |
| `GOOGLE_CLOUD_LOCATION` | `global`, where the course's Gemini models are served | ADK |
| `DATASTORE_PROJECT_ID` | The project that holds the Vertex AI Search app | `search_datastore` |
| `DATASTORE_LOCATION` | The app's location, `global` in the course (defaults to `global` if unset) | `search_datastore` |
| `DATASTORE_ENGINE_ID` | The ID of the Vertex AI Search app | `search_datastore` |
| `TOOLBOX_URL` | The URL MCP Toolbox prints when it starts (default `http://127.0.0.1:5000`) | `agent.py` |
| `MYSQL_HOST` | The public IP address of the Cloud SQL instance | Toolbox (`tools.yaml`) |
| `MYSQL_PORT` | `3306` by default | Toolbox (`tools.yaml`) |
| `MYSQL_USER` | A MySQL user with read access to the `betty` database | Toolbox (`tools.yaml`) |
| `MYSQL_PASSWORD` | That user's password | Toolbox (`tools.yaml`) |
| `GOOGLE_APPLICATION_CREDENTIALS` | Only on your own machine: absolute path to a service account key. Leave unset in the VM Lab | Google clients |

The `.env` file holds the database password. It is listed in `.gitignore` and must never be
committed or included in the submission.

## Run the MCP Toolbox server

1. Download the [MCP Database Toolbox server](https://mcp-toolbox.dev/documentation/introduction/#install-toolbox)
   for your platform (Linux AMD64 in the VM Lab). Use a current release: Toolbox 0.31.0 and
   later need `--enable-api` for the agent's `toolbox-core` client, and without that flag the
   tools fail to load with `410 Gone`. An older Toolbox rejects the flag.
2. From the `starter` folder, load the variables from `.env` (one level up) into the shell:
   ```bash
   cd starter
   export $(grep -v '^#' ../.env | xargs)
   ```
3. Start the server:
   ```bash
   /path/to/toolbox --tools-file tools.yaml --enable-api
   ```
   Add `--port 5001` (for example) if 5000 is taken.
4. It prints the URL it listens on, such as `http://127.0.0.1:5000`. Put that URL in
   `.env` as `TOOLBOX_URL` and, if you changed `.env`, run the `export` line again in the
   Toolbox terminal so the server keeps seeing the MySQL variables.

`tools.yaml` only substitutes variables that exist in the server's environment, which is why
the `MYSQL_*` values must be exported in that terminal before the server starts.

## Run the unit tests

The tests import the `starter` package with a fake Toolbox client and call `search()` with a
fake Vertex AI Search client. They need no credentials, no `.env` file and no network. They
do need the agent's own dependencies installed (Python 3.12 is what the project was written
against):

```bash
pip install -r starter/requirements.txt -r requirements-dev.txt
python -m pytest
```

With `uv` on your own machine, a fresh environment looks like this:

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r starter/requirements.txt -r requirements-dev.txt
.venv/bin/python -m pytest
```

Last run of this suite while building the project (google-adk 1.35.2, google-cloud-discoveryengine
0.13.12, toolbox-core 1.4.1): **40 passed, 0 failed**. The tests check, among other things:

- the root agent is an ADK `Agent` with the expected name, description and Gemini model, the
  instruction read from `agent-prompt.txt` with the guardrail sentence and the tool guidelines,
  and exactly the three tools in its list;
- ADK's own `AgentLoader` (what `adk web` uses) finds the agent as `starter` through the
  official `__init__.py`;
- `InMemorySessionService` is imported and instantiated in `agent.py`;
- `search()` sends a typed `discoveryengine.SearchRequest` with the serving config, the query
  and the content search spec built from the environment variables, and that results become a
  list of strings (with fakes and with the real protobuf types);
- `search_agent.py` builds an `Agent` with `google_search` and wraps it in an `AgentTool`;
- `tools.yaml` parses, has a MySQL source with `${VAR}` placeholders and a `get-product-price`
  tool with one string parameter and a `LIKE` query with a positional `?` on `products`, and
  matches the schema in `docs/betty_db.sql`;
- `agent.py` loads the product price tool through `ToolboxSyncClient` with
  `os.environ.get("TOOLBOX_URL", "http://127.0.0.1:5000")`, and explains how to start the
  server when it is unreachable.

## What can only be done in the lab

Everything below needs the live Google Cloud services of the lab account and the `adk web`
previewer. The parts marked "done in the lab" were run on December 30 and 31, 2026, inside the
Udacity VM Lab; see "Lab run notes" at the end of this section for what happened.

1. **Cloud SQL for MySQL.** Create the instance in the lab's project, note its public IP, and
   connect with Cloud Shell or a SQL client. Run the official `starter/docs/betty_db.sql`: it
   creates the `betty` database, the `products` table and ten products. Create a MySQL user
   with read access to `betty` (for example `SELECT` only) and put the host, user and password
   in `.env`. The `MYSQL_*` values in `.env.example` are placeholders.
2. **Vertex AI Search datastore.** Create a Cloud Storage bucket and upload the three PDFs
   from `starter/docs/` (`bettys-history.pdf`, `bettys-hours.pdf`, `bettys-staff.pdf`). Create
   a Vertex AI Search app with a data store connected to that bucket (unstructured documents,
   PDF), import the files and wait until the console shows them as indexed. Put the app's
   project ID, location and engine ID in `.env` (`DATASTORE_PROJECT_ID`, `DATASTORE_LOCATION`,
   `DATASTORE_ENGINE_ID`). `datastore.py` searches the app's serving config, which is the
   form the course uses; if your ID is a data store ID rather than an app ID, change the
   `serving_config` line in `search()` to use `dataStores/{engine_id}`.
3. **Start the MCP Toolbox server** with `--enable-api`, as described above, and confirm the
   agent loads the `get-product-price` tool (the `adk web` terminal prints
   `Connecting to Toolbox at ...` and no error follows).
4. **Talk to the agent** in the previewer and check each tool on its own before the graded
   conversation: a product price ("How much is Millet?"), a document question ("When are you
   open on Thursday?") and a web question ("What do parakeets eat?"). Also try a product that
   does not exist, to see the not-found path the rubric asks for.
5. **Record the assessment conversation.** Start a new session and ask the questions from the
   instructions, adapting the wording to the answers:
   - Test the Vertex AI Search datastore tool: "When are you open on Thursday?" and "Who is Betty?"
   - Test the Grounding with Google Search tool: "What kind of bird did she own?" and "What do they eat?"
   - Test the product database tool: "Can I buy that from you?"
   Take screenshots of the whole conversation showing the session ID, your prompts, the
   agent's full answers and, for every tool call, the expanded request and response panels
   (the datastore passages, the product rows or the not-found result, and the web search
   answer with its sources). Submit the `starter` folder and the screenshots as the
   classroom's Submit Project page describes, without the `.env` file.
6. **Compare the three models** as the instructions ask: change `model` in `agent.py` to
   `gemini-3.5-flash` and to `gemini-3.5-flash-lite`, reload `adk web`, and compare how often
   each picks the right tool and respects the guardrail. The comments in `agent.py` and
   `search_agent.py` explain why `gemini-3.8-flash` is the default.
7. **Budget.** The lab credits are limited. Delete the Cloud SQL instance, the Vertex AI Search
   app and the bucket when you are done.

### Live verification & screenshot evidence (December 31, 2026)

Resolved the Vertex AI Search chunk-mode configuration and grounded sub-agent attribution, then
verified all three tools inside one continuous `adk web` conversation
(session `d4eb52ad-f690-423e-ae36-960d28a3ee7d`, events `#1` through `#24`):

- **Root cause & fix 1 — Vertex AI Search `CHUNKS` mode configuration:** `datastore.py` queries
  Discovery Engine with `SearchRequest.ContentSearchSpec.SearchResultMode.CHUNKS`, which requires
  the unstructured Vertex AI Search data store to be created with
  `DocumentProcessingConfig.ChunkingConfig.LayoutBasedChunkingConfig` (and layout parsing) enabled
  at data-store creation time before importing `bettys-hours.pdf`, `bettys-history.pdf` and
  `bettys-staff.pdf` from Cloud Storage. With layout-based chunking enabled on the store and all
  three PDFs indexed (`3` documents active), `search_datastore` returns exact source-tagged PDF
  passages (`Source: bettys-hours.pdf` and `Source: bettys-history.pdf`).
- **Root cause & fix 2 — Grounding with Google Search visibility through `AgentTool`:** When a
  search sub-agent is wrapped in ADK's `AgentTool`, Gemini attaches `web_search_queries` and
  `grounding_chunks` to `llm_response.grounding_metadata` on the sub-agent response. Added
  `append_grounding_attribution` (`after_model_callback` on `web_search_agent` in
  `starter/search_agent.py`) plus `propagate_grounding_metadata = True` on `search_agent_tool`
  so both the expanded `web_search_agent` tool response panel and the assistant's chat answer
  show explicit search queries, grounded URLs and clickable source titles.
- **Cloud SQL for MySQL 8.0 + MCP Database Toolbox v1.21.0:** Imported `starter/docs/betty_db.sql`
  (10 products in `betty.products`) into Cloud SQL MySQL 8.0 and ran
  `toolbox --config tools.yaml --port 5001 --enable-api`. Verified both found products (`Millet`
  at `$8.00` and `Bird Seed Mix` at `$15.99`) and a not-found query (`live mealworms` returning
  `null`, handled gracefully by the agent).
- **Single-conversation screenshot index (`screenshots/`, session `d4eb52ad-f690-423e-ae36-960d28a3ee7d`):**
  - `00a_single_session_conversation_top.png`, `00b_single_session_conversation_middle.png`,
    `00c_single_session_conversation_bottom.png`: Full single-session conversation across all
    three tools (`search_datastore` -> `web_search_agent` -> `get-product-price`).
  - `01_datastore_hours_tool_request.png` & `01_datastore_hours_tool_response.png`: Events `#2`
    and `#3` (`search_datastore` request for Thursday hours and retrieved `bettys-hours.pdf`
    passage showing `Thursday: 9am - 5pm`).
  - `02_datastore_betty_tool_request.png` & `02_datastore_betty_tool_response.png`: Events `#6`
    and `#7` (`search_datastore` request for Betty's background and retrieved
    `bettys-history.pdf` passage about founder Betty Winger and her budgie Pip).
  - `03_web_search_diet_tool_request.png` & `03_web_search_diet_tool_response.png`: Events `#10`
    and `#11` (`web_search_agent` request and grounded Google Search response with
    `Grounded Google Search Evidence`, executed search queries and cited veterinary/avian URLs).
  - `04_db_price_found_tool_request.png` & `04_db_price_found_tool_response.png`: Events `#14`
    and `#15` (`get-product-price` SQL lookup via MCP Toolbox returning `Millet` `$8.00` and
    `Bird Seed Mix` `$15.99`).
  - `05_db_price_not_found_tool_request.png` & `05_db_price_not_found_tool_response.png`: Events
    `#20` and `#21` (`get-product-price` not-found lookup for `live mealworms` returning `null`
    and polite catalog boundary response).
  - `06_single_session_all_events_list.png`: Complete chronological event stream (`#1`–`#24`) in
    one session.
- **Unit tests:** `41 passed, 0 failed` (`python -m pytest`).
- **Cloud resource cleanup:** Deleted the temporary Cloud SQL instance, Vertex AI Search engine
  and data store, Cloud Storage bucket, and temporary credentials after capturing verification
  evidence.

## License and attribution

The files in `starter/` (apart from the completed Python and YAML code), `starter/docs/`,
`STARTER-README.md` and `LICENSE-Udacity-content.md` come from Udacity's classroom repository
`cd14768-GCP-AgenticAI-C3-Classroom`. They are Educational Content licensed under
CC BY-NC-ND 4.0 (Attribution, NonCommercial, NoDerivatives), as `LICENSE-Udacity-content.md`
states. Keep that license in mind before redistributing the starter material or modified
versions of it.
