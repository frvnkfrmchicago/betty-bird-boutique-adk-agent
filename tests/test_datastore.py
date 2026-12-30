"""Tests for the Vertex AI Search tool in starter/datastore.py (rubric: Search Tools).

The SearchServiceClient from google.cloud.discoveryengine_v1 is replaced by a
fake that records the request it receives, so no test calls Google's API.
"""

import inspect
from pathlib import Path
from types import SimpleNamespace

import pytest
from google.cloud import discoveryengine_v1 as discoveryengine
from google.protobuf.struct_pb2 import Struct

STARTER_DIR = Path(__file__).resolve().parents[1] / "starter"

GLOBAL_SERVING_CONFIG = (
    "projects/{project}/locations/{location}/collections/default_collection/"
    "engines/{engine}/servingConfigs/default_config"
)


class FakeSearchServiceClient:
    """Stands in for discoveryengine.SearchServiceClient and records the request."""

    instances = []
    results = []  # set by the tests; shared by every fake instance
    fail = False

    def __init__(self, client_options=None, **kwargs):
        self.client_options = client_options
        self.requests = []
        FakeSearchServiceClient.instances.append(self)

    def search(self, request):
        self.requests.append(request)
        if FakeSearchServiceClient.fail:
            raise RuntimeError("403 Permission denied (fake)")
        # The real method returns a pager whose iteration yields the results.
        return iter(list(FakeSearchServiceClient.results))


def chunk_result(content, uri="gs://bettys-docs-bucket/bettys-hours.pdf"):
    """A CHUNKS mode result: the passage is on result.chunk."""
    return SimpleNamespace(
        chunk=SimpleNamespace(content=content, document_metadata=SimpleNamespace(uri=uri)),
        document=None,
    )


def empty_result():
    return SimpleNamespace(chunk=SimpleNamespace(content="", document_metadata=None), document=None)


def document_result(link, extractive_answers=None, content="", name="projects/p/documents/abc"):
    """A DOCUMENTS mode result: the passage is on result.document."""
    derived = {"link": link}
    if extractive_answers:
        derived["extractive_answers"] = extractive_answers
    return SimpleNamespace(
        chunk=None,
        document=SimpleNamespace(derived_struct_data=derived, content=content, name=name),
    )


@pytest.fixture
def fake_discovery(starter_package, monkeypatch):
    """Monkeypatch the discoveryengine client class used by datastore.search()."""
    FakeSearchServiceClient.instances = []
    FakeSearchServiceClient.results = []
    FakeSearchServiceClient.fail = False
    monkeypatch.setattr(discoveryengine, "SearchServiceClient", FakeSearchServiceClient)
    return FakeSearchServiceClient


@pytest.fixture
def datastore(starter_package):
    return starter_package.datastore


def last_request(fake_discovery):
    assert len(fake_discovery.instances) == 1, "search() must create exactly one client"
    assert len(fake_discovery.instances[0].requests) == 1
    return fake_discovery.instances[0].requests[0]


def test_search_sends_a_typed_search_request_with_the_required_attributes(fake_discovery, datastore):
    fake_discovery.results = [chunk_result("We are open on Thursdays from 9am to 5pm.")]

    results = datastore.search(
        project_id="my-project",
        location="global",
        engine_id="my-engine-123",
        search_query="When are you open on Thursday?",
    )

    request = last_request(fake_discovery)
    assert isinstance(request, discoveryengine.SearchRequest)
    # Minimum attributes: serving config, query and a content search spec.
    assert request.serving_config == GLOBAL_SERVING_CONFIG.format(project="my-project", location="global", engine="my-engine-123")
    assert request.query == "When are you open on Thursday?"
    assert isinstance(request.content_search_spec, discoveryengine.SearchRequest.ContentSearchSpec)
    assert request.content_search_spec.search_result_mode == discoveryengine.SearchRequest.ContentSearchSpec.SearchResultMode.CHUNKS
    # Fine grained parameters.
    assert request.page_size == datastore.SEARCH_PAGE_SIZE and request.page_size >= 1
    assert request.query_expansion_spec.condition == discoveryengine.SearchRequest.QueryExpansionSpec.Condition.AUTO
    assert request.spell_correction_spec.mode == discoveryengine.SearchRequest.SpellCorrectionSpec.Mode.AUTO
    # Results: a list of strings with the passage and its source document.
    assert results == ["Source: bettys-hours.pdf\nWe are open on Thursdays from 9am to 5pm."]


def test_global_location_uses_the_default_endpoint(fake_discovery, datastore):
    fake_discovery.results = []
    datastore.search(project_id="p", location="global", engine_id="e", search_query="hours")
    assert fake_discovery.instances[0].client_options is None


def test_regional_location_uses_the_regional_endpoint(fake_discovery, datastore):
    fake_discovery.results = []
    datastore.search(project_id="p", location="us", engine_id="e", search_query="hours")
    assert fake_discovery.instances[0].client_options.api_endpoint == "us-discoveryengine.googleapis.com"
    assert "/locations/us/" in last_request(fake_discovery).serving_config


def test_search_results_become_a_list_of_strings_and_empty_results_are_skipped(fake_discovery, datastore):
    fake_discovery.results = [
        chunk_result("Betty opened the shop in 2010.", uri="gs://bucket/bettys-history.pdf"),
        empty_result(),
        chunk_result("Our staff: Betty and Luis.", uri="gs://bucket/bettys-staff.pdf"),
    ]

    results = datastore.search(project_id="p", location="global", engine_id="e", search_query="who works here")

    assert all(isinstance(item, str) for item in results)
    assert results == [
        "Source: bettys-history.pdf\nBetty opened the shop in 2010.",
        "Source: bettys-staff.pdf\nOur staff: Betty and Luis.",
    ]


def test_search_datastore_tool_reads_project_engine_and_location_from_environment(fake_discovery, datastore, monkeypatch):
    monkeypatch.setenv("DATASTORE_PROJECT_ID", "env-project")
    monkeypatch.setenv("DATASTORE_ENGINE_ID", "env-engine")
    monkeypatch.setenv("DATASTORE_LOCATION", "us")
    fake_discovery.results = [chunk_result("Betty is the owner of the shop.", uri="gs://bucket/bettys-staff.pdf")]

    results = datastore.search_datastore("Who is Betty?")

    request = last_request(fake_discovery)
    assert request.serving_config == GLOBAL_SERVING_CONFIG.format(project="env-project", location="us", engine="env-engine")
    assert request.query == "Who is Betty?"
    assert fake_discovery.instances[0].client_options.api_endpoint == "us-discoveryengine.googleapis.com"
    assert results == ["Source: bettys-staff.pdf\nBetty is the owner of the shop."]


def test_search_datastore_defaults_location_to_global_and_project_to_google_cloud_project(fake_discovery, datastore, monkeypatch):
    monkeypatch.delenv("DATASTORE_LOCATION", raising=False)
    monkeypatch.delenv("DATASTORE_PROJECT_ID", raising=False)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "fallback-project")
    monkeypatch.setenv("DATASTORE_ENGINE_ID", "engine-x")
    fake_discovery.results = []

    results = datastore.search_datastore("opening hours")

    request = last_request(fake_discovery)
    assert request.serving_config == GLOBAL_SERVING_CONFIG.format(project="fallback-project", location="global", engine="engine-x")
    assert fake_discovery.instances[0].client_options is None
    assert results == ["No matching passages were found in the store documents."]


def test_search_datastore_reports_missing_configuration_without_creating_a_client(fake_discovery, datastore, monkeypatch):
    for name in ("DATASTORE_PROJECT_ID", "GOOGLE_CLOUD_PROJECT", "DATASTORE_ENGINE_ID"):
        monkeypatch.delenv(name, raising=False)

    results = datastore.search_datastore("opening hours")

    assert len(results) == 1
    assert "DATASTORE_PROJECT_ID" in results[0]
    assert fake_discovery.instances == []


def test_search_datastore_reports_missing_engine_id(fake_discovery, datastore, monkeypatch):
    monkeypatch.setenv("DATASTORE_PROJECT_ID", "p")
    monkeypatch.delenv("DATASTORE_ENGINE_ID", raising=False)

    results = datastore.search_datastore("opening hours")

    assert len(results) == 1 and "DATASTORE_ENGINE_ID" in results[0]
    assert fake_discovery.instances == []


def test_search_datastore_returns_client_errors_as_text(fake_discovery, datastore, monkeypatch):
    monkeypatch.setenv("DATASTORE_PROJECT_ID", "p")
    monkeypatch.setenv("DATASTORE_ENGINE_ID", "e")
    fake_discovery.fail = True

    results = datastore.search_datastore("opening hours")

    assert results == ["Document search failed: 403 Permission denied (fake)"]


def test_format_search_results_handles_documents_mode_with_extractive_answers(datastore):
    result = document_result(
        link="gs://bucket/bettys-staff.pdf",
        extractive_answers=[{"content": "Betty founded the boutique.", "page_number": 1}],
    )
    assert datastore.format_search_results([result]) == ["Source: bettys-staff.pdf\nBetty founded the boutique."]


def test_format_search_results_handles_documents_mode_with_snippet_and_raw_content(datastore):
    snippet_only = document_result(link="gs://bucket/bettys-hours.pdf")
    snippet_only.document.derived_struct_data["snippets"] = "Open Monday to Friday."
    raw_only = document_result(link="gs://bucket/bettys-history.pdf", content="The shop opened in 2010.")
    no_link = document_result(link="", extractive_answers=[{"content": "x"}], name="projects/p/locations/global/collections/default_collection/dataStores/d/documents/bettys-staff")

    results = datastore.format_search_results([snippet_only, raw_only, no_link])

    assert results == [
        "Source: bettys-hours.pdf\nOpen Monday to Friday.",
        "Source: bettys-history.pdf\nThe shop opened in 2010.",
        "Source: bettys-staff\nx",
    ]


def test_format_search_results_works_with_real_proto_objects(datastore):
    """The real discoveryengine types: a chunk and a DOCUMENTS mode Struct."""
    chunk = discoveryengine.SearchResponse.SearchResult()
    chunk.chunk.content = "Thursdays: 9am to 8pm."
    chunk.chunk.document_metadata.uri = "gs://bucket/bettys-hours.pdf"

    document = discoveryengine.SearchResponse.SearchResult()
    derived = Struct()
    derived["link"] = "gs://bucket/bettys-staff.pdf"
    derived["extractive_answers"] = [{"content": "Betty is the owner.", "page_number": 2}]
    document.document.derived_struct_data = derived

    results = datastore.format_search_results([chunk, document])

    assert results == [
        "Source: bettys-hours.pdf\nThursdays: 9am to 8pm.",
        "Source: bettys-staff.pdf\nBetty is the owner.",
    ]


def test_datastore_module_keeps_the_google_sample_attribution_and_the_v1_classes(datastore):
    source = inspect.getsource(datastore)

    assert "https://cloud.google.com/generative-ai-app-builder/docs/samples/genappbuilder-search" in source
    assert "from google.cloud import discoveryengine_v1 as discoveryengine" in source
    assert "discoveryengine.SearchRequest(" in source
    # The tool function is documented with a docstring (ADK shows it to the model).
    assert datastore.search_datastore.__doc__
    assert "search_query" in datastore.search_datastore.__doc__
    # The tool function is defined in datastore.py, next to search().
    assert datastore.search_datastore.__module__ == "starter.datastore"
