"""Shared fixtures for the test suite.

Every test runs without network access:

* ``fake_toolbox`` (autouse) replaces ``toolbox_core.ToolboxSyncClient`` with a
  recording fake before the ``starter`` package is imported, so loading the
  product price tool never opens a connection.
* ``starter_package`` imports the ``starter`` package from scratch (ADK's
  ``adk web`` does the same) and drops it again after the test, so each test
  sees a freshly built ``root_agent``.
"""

import importlib
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = PROJECT_ROOT / "starter"
PACKAGE_NAME = "starter"

# Make "import starter" work when pytest starts from the project folder.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class FakeToolboxSyncTool:
    """Stands in for toolbox_core's ToolboxSyncTool: a callable with a name and a docstring."""

    def __init__(self, name, description=""):
        self.__name__ = name
        self.__doc__ = description
        self.calls = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return []


class FakeToolboxSyncClient:
    """Stands in for toolbox_core.ToolboxSyncClient and records how it is used."""

    instances = []
    fail = False

    def __init__(self, url, client_headers=None, **kwargs):
        self.url = url
        self.client_headers = client_headers
        self.loaded_tools = []
        FakeToolboxSyncClient.instances.append(self)

    def load_tool(self, name, **kwargs):
        if FakeToolboxSyncClient.fail:
            raise ConnectionError("connection refused (fake)")
        self.loaded_tools.append(name)
        return FakeToolboxSyncTool(name, f"Fake tool {name} loaded from the fake Toolbox server.")

    def close(self):
        pass


def _purge_package():
    """Forget the starter package and its submodules, so the next import re-runs them."""
    for module_name in [name for name in sys.modules if name == PACKAGE_NAME or name.startswith(PACKAGE_NAME + ".")]:
        del sys.modules[module_name]


@pytest.fixture(autouse=True)
def fake_toolbox(monkeypatch):
    """Replace ToolboxSyncClient everywhere, so no test can reach a Toolbox server."""
    import toolbox_core

    FakeToolboxSyncClient.instances = []
    FakeToolboxSyncClient.fail = False
    monkeypatch.setattr(toolbox_core, "ToolboxSyncClient", FakeToolboxSyncClient)
    return FakeToolboxSyncClient


@pytest.fixture
def starter_package(fake_toolbox):
    """Import the starter package with the fake Toolbox in place, then forget it again."""
    _purge_package()
    package = importlib.import_module(PACKAGE_NAME)
    yield package
    _purge_package()
