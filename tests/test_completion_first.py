from copy import deepcopy
import json
from pathlib import Path
import pytest

from openremaster.portfolio import completion_first_projection, planning_report

POLICY = json.loads((Path(__file__).resolve().parents[1] / "portfolio/completion-first.json").read_text())

def report(projects):
    return {"tasks": [{"task_id": p, "project": p, "state": "READY"} for p in projects]}

def test_completion_first_order_and_scopes():
    out = completion_first_projection(report([
        "OpenCadaver", "OpenZork", "OpenKyrandia1", "OpenROTH", "OpenZak",
        "OpenKyrandia2", "OpenZorkNemesis", "OpenAzraelSequel",
        "OpenUnderworld", "OpenFallout2", "openremaster-framework",
    ]), POLICY)
    assert [t["priority"] for t in out["tasks"][:5]] == ["P0","P1","P2","P3","P4"]
    rows = {t["project"]: t for t in out["tasks"]}
    assert rows["OpenKyrandia2"]["portfolio_disposition"] == "INCUBATION_READ_ONLY"
    assert rows["OpenZorkNemesis"]["portfolio_disposition"] == "INCUBATION_READ_ONLY"
    assert rows["OpenAzraelSequel"]["portfolio_disposition"] == "SEPARATE_AZRAEL_LINE_PAUSED"
    assert rows["OpenUnderworld"]["portfolio_disposition"] == "CLOSED_ARCHIVED"
    assert rows["OpenFallout2"]["portfolio_disposition"] == "CLOSED_ARCHIVED"
    assert sum(g["target_basis_points"] for g in out["allocation_pools"]) == 10000
    assert all(t["execution_authority"] is False and t["milestone"] == "UNKNOWN" for t in out["tasks"])
    assert all(t["planning_eligibility"] == "READY" for t in out["tasks"])

@pytest.mark.parametrize("key,value", [
    ("game_automation_paused", False), ("production", "GO"), ("execution_authority", True),
    ("closed_projects", []), ("separate_projects", []), ("schema_version", "2.0"),
    ("milestones", []),
])
def test_fail_closed(key, value):
    policy = deepcopy(POLICY)
    policy[key] = value
    with pytest.raises(ValueError):
        completion_first_projection(report(["OpenKyrandia1"]), policy)

def test_reject_allocation_or_guard_drift():
    policy = deepcopy(POLICY)
    policy["groups"][0]["target_basis_points"] = 9000
    with pytest.raises(ValueError):
        completion_first_projection(report(["OpenKyrandia1"]), policy)
    policy = deepcopy(POLICY)
    policy["guards"]["wip_per_project"] = 2
    with pytest.raises(ValueError):
        completion_first_projection(report(["OpenKyrandia1"]), policy)

def test_existing_report_preserves_evidence_gate_and_legacy_api():
    tasks = [{"id":"t","project":"openkyrandia1","depends_on":[]}]
    projects = [{"id":"openkyrandia1","local_state":"UNKNOWN"}]
    original = planning_report(tasks, projects, {}, {})
    new = planning_report(tasks, projects, {}, {}, completion_policy=POLICY)
    assert new["tasks"] == original["tasks"]
    assert new["counts"] == original["counts"]
    assert new["completion_first"]["tasks"][0]["planning_eligibility"] == "BLOCKED_LOCAL"
    assert new["completion_first"]["tasks"][0]["portfolio_disposition"] == "GAME_DEVELOPMENT_PAUSED"
