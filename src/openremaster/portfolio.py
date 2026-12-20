from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Iterable

from .evidence import EvidenceGraph

VALID_CHECKPOINT_STATES = {"UNKNOWN", "CANDIDATE", "VERIFIED", "FALSIFIED", "BLOCKED"}

@dataclass(frozen=True)
class ProjectCheckpoint:
    project_id: str
    checkpoint_id: str
    repo: str | None
    branch: str | None
    head: str | None
    tree_identity: str | None
    local_snapshot: str | None
    corpus_refs: tuple[str, ...]
    validation_state: str
    attestations: tuple[str, ...]
    tasks: tuple[str, ...]
    next_action: str

    def validate(self, evidence: EvidenceGraph | None = None) -> None:
        if not self.project_id.strip() or not self.checkpoint_id.strip():
            raise ValueError("project_id and checkpoint_id are required")
        if self.validation_state not in VALID_CHECKPOINT_STATES:
            raise ValueError("invalid checkpoint validation state")
        if self.validation_state == "VERIFIED" and not self.attestations:
            raise ValueError("verified checkpoint requires attestations")
        if self.local_snapshot is None and self.validation_state in {"CANDIDATE", "VERIFIED"}:
            raise ValueError("candidate/verified checkpoint requires local snapshot")
        if evidence is not None:
            known = set(evidence.ids())
            missing = sorted(set(self.attestations) - known)
            if missing:
                raise ValueError("missing evidence attestations: " + ",".join(missing))

    def occurrence_id(self) -> str:
        self.validate()
        payload = {
            "project_id": self.project_id,
            "checkpoint_id": self.checkpoint_id,
            "repo": self.repo,
            "branch": self.branch,
            "head": self.head,
            "tree_identity": self.tree_identity,
            "local_snapshot": self.local_snapshot,
            "corpus_refs": sorted(self.corpus_refs),
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return sha256(encoded.encode("utf-8")).hexdigest()

def validate_task_dag(tasks: Iterable[dict]) -> None:
    records = {t["id"]: t for t in tasks}
    if len(records) != len(list(tasks)):
        raise ValueError("duplicate task id")
    for task in records.values():
        for dep in task.get("depends_on", []):
            if dep not in records:
                raise ValueError(f"unknown dependency: {task['id']} -> {dep}")
    visiting: set[str] = set()
    visited: set[str] = set()
    def visit(task_id: str) -> None:
        if task_id in visiting:
            raise ValueError(f"task dependency cycle at {task_id}")
        if task_id in visited:
            return
        visiting.add(task_id)
        for dep in records[task_id].get("depends_on", []):
            visit(dep)
        visiting.remove(task_id)
        visited.add(task_id)
    for task_id in sorted(records):
        visit(task_id)


ELIGIBILITY = {"READY", "READY_FOR_WORK", "BLOCKED_LOCAL", "BLOCKED_EVIDENCE", "BLOCKED_DEPENDENCY"}

@dataclass(frozen=True)
class TaskEligibility:
    task_id: str
    state: str
    reasons: tuple[str, ...] = ()

def evaluate_task_eligibility(
    task: dict,
    project: dict,
    completed_tasks: set[str],
    checkpoint: ProjectCheckpoint | None = None,
    evidence: EvidenceGraph | None = None,
) -> TaskEligibility:
    reasons: list[str] = []
    missing_deps = sorted(set(task.get("depends_on", ())) - completed_tasks)
    if missing_deps:
        return TaskEligibility(task["id"], "BLOCKED_DEPENDENCY", tuple(missing_deps))

    if project.get("local_state") == "UNKNOWN":
        return TaskEligibility(task["id"], "BLOCKED_LOCAL", ("local_state_unknown",))

    if checkpoint is None:
        return TaskEligibility(task["id"], "BLOCKED_EVIDENCE", ("checkpoint_missing",))

    try:
        checkpoint.validate(evidence)
    except ValueError as exc:
        return TaskEligibility(task["id"], "BLOCKED_EVIDENCE", (str(exc),))

    if checkpoint.validation_state in {"UNKNOWN", "BLOCKED", "FALSIFIED"}:
        return TaskEligibility(task["id"], "BLOCKED_EVIDENCE", (checkpoint.validation_state.lower(),))

    # Candidate checkpoints may be handed to Work for bounded implementation;
    # only independently attested VERIFIED checkpoints are directly executable.
    if checkpoint.validation_state == "CANDIDATE":
        return TaskEligibility(task["id"], "READY_FOR_WORK")
    return TaskEligibility(task["id"], "READY")


@dataclass(frozen=True)
class PreflightOccurrence:
    occurrence_id: str
    project_id: str
    payload: dict

def ingest_preflight(payload: dict, expected_project_id: str | None = None) -> PreflightOccurrence:
    required = {"schema_version","project_id","captured_at","git","worktrees","changes","inputs","safe_to_plan_sync"}
    missing = sorted(required - set(payload))
    if missing:
        raise ValueError("missing preflight fields: " + ",".join(missing))
    if payload["schema_version"] != "1.0":
        raise ValueError("unsupported preflight schema")
    if expected_project_id is not None and payload["project_id"] != expected_project_id:
        raise ValueError("preflight project mismatch")
    git = payload["git"]
    for field in ("repo_path","branch","head","upstream","remotes"):
        if field not in git:
            raise ValueError(f"missing preflight git field: {field}")
    changes = payload["changes"]
    for field in ("staged","unstaged","untracked"):
        if field not in changes:
            raise ValueError(f"missing preflight changes field: {field}")
    if payload["safe_to_plan_sync"] and (
        not git["head"] or changes["staged"] or changes["unstaged"] or changes["untracked"]
    ):
        raise ValueError("unsafe preflight claims safe_to_plan_sync")
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    oid = sha256(canonical.encode("utf-8")).hexdigest()
    return PreflightOccurrence(oid, payload["project_id"], payload)

def planning_projection(
    tasks: Iterable[dict],
    projects: Iterable[dict],
    preflights: dict[str, PreflightOccurrence],
    checkpoints: dict[str, ProjectCheckpoint],
    evidence: EvidenceGraph | None = None,
    completed_tasks: set[str] | None = None,
) -> tuple[TaskEligibility, ...]:
    completed = completed_tasks or set()
    project_map = {p["id"]: dict(p) for p in projects}
    out: list[TaskEligibility] = []
    for task in tasks:
        project = project_map[task["project"]]
        occurrence = preflights.get(task["project"])
        if occurrence is not None:
            project["local_state"] = "CAPTURED"
        out.append(evaluate_task_eligibility(
            task, project, completed, checkpoints.get(task["project"]), evidence
        ))
    return tuple(out)


class PreflightOccurrenceStore:
    """Immutable content-addressed storage for local preflight occurrences."""
    def __init__(self, root):
        from pathlib import Path
        self.root = Path(root)

    def _path(self, occurrence_id: str):
        return self.root / occurrence_id[:2] / f"{occurrence_id}.json"

    def put(self, occurrence: PreflightOccurrence) -> str:
        canonical = json.dumps(
            occurrence.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ) + "\n"
        encoded = canonical.encode("utf-8")
        expected = sha256(canonical[:-1].encode("utf-8")).hexdigest()
        if expected != occurrence.occurrence_id:
            raise ValueError("preflight occurrence identity mismatch")
        path = self._path(occurrence.occurrence_id)
        if path.exists():
            if path.read_bytes() != encoded:
                raise ValueError("immutable preflight occurrence collision")
            return occurrence.occurrence_id
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encoded)
        return occurrence.occurrence_id

    def get(self, occurrence_id: str) -> PreflightOccurrence:
        path = self._path(occurrence_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        occurrence = ingest_preflight(payload)
        if occurrence.occurrence_id != occurrence_id:
            raise ValueError("stored preflight occurrence identity mismatch")
        return occurrence

def planning_report(
    tasks: Iterable[dict],
    projects: Iterable[dict],
    preflights: dict[str, PreflightOccurrence],
    checkpoints: dict[str, ProjectCheckpoint],
    evidence: EvidenceGraph | None = None,
    completed_tasks: set[str] | None = None,
    completion_policy: dict | None = None,
) -> dict:
    task_list = list(tasks)
    results = planning_projection(
        task_list, projects, preflights, checkpoints, evidence, completed_tasks
    )
    counts = {state: 0 for state in sorted(ELIGIBILITY)}
    records = []
    for task, result in zip(task_list, results):
        counts[result.state] += 1
        records.append({
            "task_id": result.task_id,
            "project": task["project"],
            "state": result.state,
            "reasons": list(result.reasons),
            "action": task.get("action", ""),
        })
    result = {
        "schema_version": "1.0",
        "counts": counts,
        "tasks": records,
    }
    if completion_policy is not None:
        result["completion_first"] = completion_first_projection(result, completion_policy)
    return result

# Completion First is a read-only planning projection. It never grants admission.
def completion_first_projection(report: dict, policy: dict) -> dict:
    if (
        policy.get("schema_version") != "1.0"
        or policy.get("policy_id") != "ORF3-COMPLETION-FIRST-20261220-01"
        or policy.get("scope") != "NON_AZRAEL_PORTFOLIO"
        or policy.get("status") != "OWNER_APPROVED_PLANNING_ONLY_NATIVE_ADOPTION_PENDING"
        or policy.get("mode") != "LOCAL_DEV"
        or policy.get("production") != "HOLD"
        or policy.get("game_automation_paused") is not True
        or policy.get("execution_authority") is not False
    ):
        raise ValueError("Completion First must remain planning-only during pause")
    expected_guards = {
        "max_active_workers": 3, "max_global_heavy_executions": 3,
        "wip_per_project": 1, "gui_slots": 1,
        "max_active_managed_until_qualified": 1, "no_new_scheduler": True,
        "no_new_writer": True, "no_auto_retry_hold": True, "source_read_only": True,
    }
    if policy.get("guards") != expected_guards:
        raise ValueError("Completion First guard mismatch")
    groups = policy.get("groups", [])
    expected = [
        ("completion-1", "P1", ("openkyrandia1",), 5000),
        ("completion-2", "P2", ("openzork",), 2500),
        ("completion-3", "P3", ("opencadaver",), 1500),
        ("research-qa", "P4", ("openroth",), 1000),
    ]
    signature = [(g.get("id"), g.get("priority"), tuple(g.get("project_ids", ())),
                  g.get("target_basis_points")) for g in groups]
    if signature != expected or groups[1].get("edition") != "ZorkNemesis" or groups[3].get("shared_with_other_nonclosed_research") is not True:
        raise ValueError("Completion First allocation or edition mismatch")
    closed = {"openunderworld", "openunderworld2", "openunderworld-complete", "openuw1", "openuw2", "openfallout1", "openfallout2"}
    separate = {"openazrael", "openazrael-retail", "openazrael-demo", "openazraelsequel"}
    framework = {"openremaster-framework", "openremasterframework"}
    if (set(policy.get("closed_projects", ())) != closed or
        set(policy.get("separate_projects", ())) != separate or
        set(policy.get("framework_projects", ())) != framework):
        raise ValueError("Completion First project scope mismatch")
    milestones = ["SOURCE_VERIFIED", "INTERACTIVE_SCENE", "VERTICAL_SLICE",
                  "GAME_LOGIC_COMPLETE", "END_TO_END_PLAYABLE", "AUDIOVISUAL_QA",
                  "RELEASE_CANDIDATE"]
    if policy.get("milestones") != milestones:
        raise ValueError("Completion First milestone contract mismatch")
    by_project = {p: g for g in groups for p in g["project_ids"]}
    projected = []
    for task in report.get("tasks", []):
        project = task["project"].casefold()
        group = by_project.get(project)
        if project in closed:
            priority, disposition, pool = None, "CLOSED_ARCHIVED", None
        elif project in separate:
            priority, disposition, pool = None, "SEPARATE_AZRAEL_LINE_PAUSED", None
        elif project in framework:
            priority, disposition, pool = "P0", "FRAMEWORK_ONLY_EXISTING_ADMISSION_REQUIRED", None
        elif group is not None:
            priority, disposition, pool = group["priority"], "GAME_DEVELOPMENT_PAUSED", group["id"]
        else:
            priority, disposition, pool = None, "INCUBATION_READ_ONLY", "research-qa"
        projected.append({
            "task_id": task["task_id"], "project": task["project"],
            "priority": priority, "allocation_pool": pool,
            "planning_eligibility": task["state"], "portfolio_disposition": disposition,
            "execution_authority": False,
            "milestone": "UNKNOWN",  # No gameplay milestone is inferred from technical eligibility.
        })
    projected.sort(key=lambda t: (t["priority"] is None, t["priority"] or "", t["project"], t["task_id"]))
    return {"policy_id": policy["policy_id"], "mode": "PLANNING_ONLY",
            "game_automation_paused": True, "production": "HOLD",
            "execution_authority": False, "allocation_pools": groups,
            "milestones": milestones, "tasks": projected}
