"""Step 5 tests: Compiled LangGraph StateGraph orchestration, typed agent_messages, Neon runs persistence, and concurrency."""
from concurrent.futures import ThreadPoolExecutor
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from project.api.config import Settings, get_settings
from project.api.graph_runner import MAKEWISE_GRAPH, run_makewise_graph
from project.api.schemas import RequestRunResult
from project.api.store import MemoryStore, PostgresStore, get_store
from project.contracts.models import Assessment, Assignment, Brief
from project.main import app


def test_compiled_langgraph_nodes_and_split_trace_messages():
    node_names = set(MAKEWISE_GRAPH.get_graph().nodes.keys())
    assert {
        "decompose_and_retrieve",
        "assess_pathways",
        "revise_shortlist",
        "recheck_splits",
        "finalize_trace",
    }.issubset(node_names)

    store = MemoryStore()
    makers = store.list_makers()
    res, trace = run_makewise_graph(
        Brief(
            idea="200 plain cotton bags",
            quantity=200,
            unit="bag",
            material="cotton",
            deadline_days=14,
            budget_lkr=140000,
            divisible=True,
        ),
        makers,
    )
    assert res.assessment is not None
    assert res.assessment.status == "feasible"
    assert res.assessment.plan_type == "split"
    nodes_visited = [m["node"] for m in res.agent_messages]
    assert nodes_visited == [
        "decompose_and_retrieve",
        "assess_pathways",
        "recheck_splits",
        "finalize_trace",
    ]
    assert any("Agent 2 rechecked split" in step for step in trace)


def test_api_discovery_plan_exposes_selectable_pathways_and_agent_messages():
    store = MemoryStore()
    settings = Settings(
        web_origin="http://localhost:5173",
        database_url="",
        firebase_project_id="",
        google_application_credentials="",
        model_provider="fixture",
        allow_local_dev_auth=True,
    )
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)
    try:
        res = client.post(
            "/api/v1/discovery/plan",
            json={"brief": {"idea": "I want a custom made shiny award, no resin", "budget_lkr": 50000, "deadline_days": 15}},
        )
        assert res.status_code == 200
        data = res.json()["result"]
        assert "no resin" in data["exclusions"]
        assert len(data["assessment"]["selectable_options"]) >= 4
        assert len(data["agent_messages"]) >= 3
    finally:
        app.dependency_overrides.clear()


def test_concurrent_graph_invocations_do_not_bleed_state():
    store = MemoryStore()
    makers = store.list_makers()
    briefs = [
        Brief(idea="200 plain cotton bags", quantity=200, unit="bag", material="cotton", deadline_days=14, divisible=True),
        Brief(idea="I want a custom made shiny award, no resin", budget_lkr=50000, deadline_days=15),
        Brief(idea="Something completely unclear"),
        Brief(idea="60 forged brass ornaments", quantity=60, unit="piece", material="brass", deadline_days=2),
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda b: run_makewise_graph(b, makers), briefs))

    assert results[0][0].assessment and results[0][0].assessment.plan_type == "split"
    assert "no resin" in results[1][0].exclusions
    assert results[2][0].assessment is None and results[2][0].candidates == []
    assert results[3][0].assessment and results[3][0].assessment.status == "infeasible"


def test_postgres_runs_agent_messages_persistence():
    settings = get_settings()
    if not settings.postgres_enabled:
        pytest.skip("DATABASE_URL is not configured.")
    store = PostgresStore(settings.database_url)
    suffix = uuid.uuid4().hex[:8]
    buyer_uid = f"test-graph-buyer-{suffix}"
    req_id: str | None = None
    try:
        with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO accounts (firebase_uid, role) VALUES (%s, 'buyer')",
                (buyer_uid,),
            )
            conn.commit()
        brief = Brief(idea="50 forged brass event ornaments", quantity=50, unit="piece", material="brass", deadline_days=12)
        run_res, trace = run_makewise_graph(brief, store.list_makers())
        req = store.create_request(buyer_uid, brief, run_res, trace)
        req_id = req.id
        reloaded = store.get_request(req_id)
        assert reloaded is not None
        assert len(reloaded.result.agent_messages) >= 3
        assert reloaded.result.agent_messages[0]["node"] == "decompose_and_retrieve"
    finally:
        with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
            if req_id:
                cur.execute("DELETE FROM runs WHERE request_id = %s::uuid", (req_id,))
                cur.execute("DELETE FROM requests WHERE id = %s::uuid", (req_id,))
            cur.execute("DELETE FROM accounts WHERE firebase_uid = %s", (buyer_uid,))
            conn.commit()
