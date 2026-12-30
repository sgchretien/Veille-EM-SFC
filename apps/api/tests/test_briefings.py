from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api.routers.api.v1 import briefings as briefings_module


def test_briefings_require_a_caller(client: TestClient) -> None:
    response = client.get("/api/v1/briefings")

    assert response.status_code == 401


def test_run_briefing_starts_the_workflow(
    monkeypatch: pytest.MonkeyPatch, client: TestClient
) -> None:
    async def fake_start_workflow(workflow_class, workflow_input, *, wait_for_result):
        return SimpleNamespace(execution_id="execution-1")

    monkeypatch.setattr(briefings_module, "start_workflow", fake_start_workflow)

    response = client.post("/api/v1/briefings/run", headers={"x-apps-token": "test"})

    assert response.status_code == 202
    assert response.json() == {"execution_id": "execution-1"}
