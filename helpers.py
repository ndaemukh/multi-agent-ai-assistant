from __future__ import annotations

import csv
import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime
from io import BytesIO, StringIO
from pathlib import Path
from textwrap import fill
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile


PROJECT_ROOT = Path(__file__).resolve().parent
RUN_HISTORY_PATH = PROJECT_ROOT / "data" / "research" / "run_history.json"
EXPORTS_DIR = PROJECT_ROOT / "data" / "research" / "exports"

AGENT_REGISTRY = {
    "Research agent": {
        "role": "research agent",
        "focus": "Clarify outcome, stakeholders, constraints, and information gaps.",
    },
    "Data analyst": {
        "role": "data analyst",
        "focus": "Translate the task into measurable success criteria and evaluation signals.",
    },
    "Coding agent": {
        "role": "coding agent",
        "focus": "Turn the plan into a minimal, testable implementation path.",
    },
    "Report writer": {
        "role": "report writer",
        "focus": "Summarize the delivery plan, decision points, and next action.",
    },
}

SAFE_TOOL_ADAPTERS = {
    "Validation checklist": "List the exact smoke tests and artifact checks before declaring the work done.",
    "README outline": "Add the sections that should be updated in the README after implementation.",
    "Dataset brief": "Call out which dataset or sample inputs the execution path depends on.",
    "Risk register": "Turn soft concerns into explicit delivery, product, and validation risks.",
}

WORKSPACE_TYPES = {
    "Project kickoff": {
        "headline": "Turn a loose request into a shippable brief.",
        "deliverables": ["Problem framing", "Milestone plan", "Validation checks"],
    },
    "Roadmap builder": {
        "headline": "Sequence delivery into phases with visible dependencies.",
        "deliverables": ["Phase plan", "Dependency map", "Decision log"],
    },
    "Experiment review": {
        "headline": "Review a model or prototype run and decide what to do next.",
        "deliverables": ["Evidence readout", "Risk summary", "Recommended next experiment"],
    },
    "PR planning": {
        "headline": "Break a code change into reviewable implementation slices.",
        "deliverables": ["Change plan", "Test plan", "Reviewer checklist"],
    },
    "Model audit": {
        "headline": "Audit data, metrics, and operational risk before promotion.",
        "deliverables": ["Audit memo", "Risk register", "Promotion decision"],
    },
}

SAMPLE_WORKSPACES = {
    "Kickoff sample": {
        "workspace_type": "Project kickoff",
        "task": "Launch a local-first AI support assistant for customer operations.",
        "memory": "Keep the first release usable without provider APIs. Prioritize evidence, rollout safety, and demo quality.",
        "notes": "Customer operations wants a polished demo by next Friday. The assistant should answer policy questions, summarize handoff notes, and route next actions.",
        "diff_text": "",
        "csv_text": "team,weekly_tickets,avg_handle_time\nOps,820,9.8\nSupport,1170,7.4\nSuccess,410,11.2\n",
    },
    "PR sample": {
        "workspace_type": "PR planning",
        "task": "Prepare a review plan for a release that upgrades the portfolio launcher and the object detection UI.",
        "memory": "Protect the validator, keep public entrypoints stable, and separate optional heavy runtimes from default flows.",
        "notes": "Review focus is product polish, not backend rewrites.",
        "diff_text": "diff --git a/app.py b/app.py\n+ added benchmark gallery\n+ added runtime badges\n- removed old placeholder warning\n",
        "csv_text": "",
    },
    "Audit sample": {
        "workspace_type": "Model audit",
        "task": "Audit whether the forecasting project is ready to present as a flagship portfolio piece.",
        "memory": "Honesty beats inflated claims. The baseline may remain the winning story.",
        "notes": "Need a publishable recommendation, not only raw metrics.",
        "diff_text": "",
        "csv_text": "symbol,skill_vs_naive,risk_score,regime\nAAPL,0.00,0.80,bearish\nAMZN,0.01,0.79,bullish\nMSFT,0.01,0.57,range-bound\n",
    },
    "Roadmap sample": {
        "workspace_type": "Roadmap builder",
        "task": "Sequence the next completion tranche for the weaker portfolio projects without reopening the stronger case studies.",
        "memory": "Optimize for portfolio impact. Keep local-first as the default runtime and avoid adding uncontrolled tool use.",
        "notes": "The weakest stories are image generation, multi-agent, content generation, and forecasting. The plan should end with a README and launcher sync.",
        "diff_text": "",
        "csv_text": "project,priority,reason\nai-image-generator-app,1,largest first-impression gap\nmulti-agent-ai-assistant,2,needs stronger brief outputs\nai-content-generator,3,needs better campaign structure\n",
    },
    "Experiment sample": {
        "workspace_type": "Experiment review",
        "task": "Review the current object detection benchmark and decide whether the semantic upgrade path should stay secondary or become featured.",
        "memory": "Fallback remains the honest default. Promotion must follow saved benchmark evidence, not preference.",
        "notes": "The current comparison artifact already shows a positive YOLO coverage gain, but the browser story should keep the default attention path clear.",
        "diff_text": "diff --git a/app.py b/app.py\n+ added side-by-side benchmark cards\n+ clarified YOLO labels in comparison view\n",
        "csv_text": "mode,coverage_iou,count_error,semantic_match_rate\nfallback,0.27,0.33,0.00\nyolo,0.61,0.00,1.00\n",
    },
}


@dataclass
class AgentStep:
    name: str
    focus: str
    output: str
    checklist: list[str]
    next_handoff: str


@dataclass
class AgentArtifact:
    title: str
    summary: str
    bullet_points: list[str]


@dataclass
class CritiqueRound:
    reviewer: str
    target: str
    concern: str
    resolution: str


@dataclass
class NormalizedInput:
    source: str
    summary: str
    evidence: str
    recommended_use: str
    signals: list[str] = field(default_factory=list)
    metrics: list[str] = field(default_factory=list)
    highlights: list[str] = field(default_factory=list)


@dataclass
class OwnershipItem:
    owner: str
    responsibility: str
    trigger: str


@dataclass
class AgentRun:
    run_id: str
    created_at: str
    workspace_type: str
    summary: str
    next_action: str
    steps: list[AgentStep]
    artifacts: list[AgentArtifact]
    critique: list[str]
    adapters_used: list[str]
    assumptions: list[str]
    dependencies: list[str]
    risks: list[str]
    milestones: list[str]
    open_questions: list[str]
    adapter_digest: list[str]
    critique_rounds: list[CritiqueRound]
    normalized_inputs: list[NormalizedInput]
    ownership_plan: list[OwnershipItem]
    export_manifest: list[dict[str, str]] = field(default_factory=list)

    def as_markdown(self) -> str:
        lines = [
            "# Multi-Agent Execution Brief",
            "",
            f"Run ID: {self.run_id}",
            f"Created at: {self.created_at}",
            f"Workspace: {self.workspace_type}",
            "",
            "## Summary",
            self.summary,
            "",
            "## Next Action",
            self.next_action,
            "",
            "## Assumptions",
            *[f"- {item}" for item in self.assumptions],
            "",
            "## Dependencies",
            *[f"- {item}" for item in self.dependencies],
            "",
            "## Risk Register",
            *[f"- {item}" for item in self.risks],
            "",
            "## Milestones",
            *[f"- {item}" for item in self.milestones],
            "",
            "## Open Questions",
            *[f"- {item}" for item in self.open_questions],
            "",
            "## Adapter Digest",
            *[f"- {item}" for item in self.adapter_digest],
            "",
            "## Normalized Inputs",
        ]
        for item in self.normalized_inputs:
            lines.extend(
                [
                    f"- {item.source}: {item.summary}",
                    f"  Evidence: {item.evidence}",
                    f"  Use: {item.recommended_use}",
                ]
            )
            if item.metrics:
                lines.extend([f"  Metrics: {', '.join(item.metrics)}"])
            if item.signals:
                lines.extend([f"  Signals: {', '.join(item.signals)}"])
            if item.highlights:
                lines.extend([f"  Highlights: {', '.join(item.highlights)}"])
        lines.extend(
            [
                "",
                "## Next-Step Ownership",
                *[f"- {item.owner}: {item.responsibility} ({item.trigger})" for item in self.ownership_plan],
                "",
                "## Export Pack",
                *[
                    f"- {item.get('asset', 'Artifact')}: {item.get('purpose', '')} [{item.get('filename', '')}]"
                    for item in self.export_manifest
                ],
                "",
                "## Artifacts",
            ]
        )
        for artifact in self.artifacts:
            lines.extend(["", f"### {artifact.title}", artifact.summary, *[f"- {item}" for item in artifact.bullet_points]])
        lines.extend(["", "## Critique", *[f"- {item}" for item in self.critique], "", "## Critique Rounds"])
        for round_item in self.critique_rounds:
            lines.extend(
                [
                    "",
                    f"### {round_item.reviewer} -> {round_item.target}",
                    f"Concern: {round_item.concern}",
                    f"Resolution: {round_item.resolution}",
                ]
            )
        lines.extend(["", "## Agent Steps"])
        for step in self.steps:
            lines.extend(
                [
                    "",
                    f"### {step.name}",
                    f"Focus: {step.focus}",
                    step.output,
                    "Checklist:",
                    *[f"- {item}" for item in step.checklist],
                    f"Handoff: {step.next_handoff}",
                ]
            )
        return "\n".join(lines)

    def as_export_bundle(self) -> dict[str, object]:
        return {
            "run_id": self.run_id,
            "created_at": self.created_at,
            "workspace_type": self.workspace_type,
            "summary": self.summary,
            "next_action": self.next_action,
            "steps": [asdict(step) for step in self.steps],
            "artifacts": [asdict(artifact) for artifact in self.artifacts],
            "critique": self.critique,
            "adapters_used": self.adapters_used,
            "assumptions": self.assumptions,
            "dependencies": self.dependencies,
            "risks": self.risks,
            "milestones": self.milestones,
            "open_questions": self.open_questions,
            "adapter_digest": self.adapter_digest,
            "critique_rounds": [asdict(round_item) for round_item in self.critique_rounds],
            "normalized_inputs": [asdict(item) for item in self.normalized_inputs],
            "ownership_plan": [asdict(item) for item in self.ownership_plan],
            "export_manifest": self.export_manifest,
        }


def call_openai(role: str, task: str, context: str = "") -> str | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None

    client = OpenAI(api_key=api_key)
    response = client.responses.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        input=[
            {"role": "system", "content": f"You are the {role}. Be concise, practical, and implementation-focused."},
            {"role": "user", "content": f"Task: {task}\n\nContext:\n{context}"},
        ],
    )
    return response.output_text


def _ensure_history_store() -> None:
    RUN_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not RUN_HISTORY_PATH.exists():
        RUN_HISTORY_PATH.write_text("[]", encoding="utf-8")


def load_saved_runs() -> list[dict]:
    _ensure_history_store()
    return json.loads(RUN_HISTORY_PATH.read_text(encoding="utf-8"))


def save_runs(runs: list[dict]) -> None:
    _ensure_history_store()
    RUN_HISTORY_PATH.write_text(json.dumps(runs, indent=2), encoding="utf-8")


def summarize_diff(diff_text: str) -> str:
    lines = [line for line in diff_text.splitlines() if line.strip()]
    files = sum(1 for line in lines if line.startswith("diff --git"))
    additions = sum(1 for line in lines if line.startswith("+") and not line.startswith("+++"))
    deletions = sum(1 for line in lines if line.startswith("-") and not line.startswith("---"))
    if not lines:
        return "No diff adapter input supplied."
    return f"Diff adapter captured {files or 1} file scopes, {additions} additions, and {deletions} deletions."


def summarize_notes(notes: str) -> str:
    cleaned = " ".join(notes.split())
    if not cleaned:
        return "No notes adapter input supplied."
    return f"Notes adapter normalized {len(cleaned.split())} words of stakeholder context."


def _notes_metrics(notes: str) -> list[str]:
    cleaned = " ".join(notes.split())
    if not cleaned:
        return []
    sentence_count = max(cleaned.count("."), cleaned.count("!"), cleaned.count("?"), 1)
    return [
        f"{len(cleaned.split())} words",
        f"{sentence_count} sentence blocks",
    ]


def _notes_signals(notes: str) -> list[str]:
    lowered = notes.lower()
    signals: list[str] = []
    if any(token in lowered for token in ["must", "need", "should", "avoid", "keep", "without"]):
        signals.append("Contains explicit constraint language.")
    if any(token in lowered for token in ["today", "tomorrow", "week", "sprint", "phase", "before", "after", "friday"]):
        signals.append("Contains sequencing or time pressure cues.")
    if any(token in lowered for token in ["customer", "user", "stakeholder", "team", "review", "manager"]):
        signals.append("Contains direct stakeholder framing.")
    return signals or ["General context only; no obvious constraints or timing cues detected."]


def _notes_highlights(notes: str) -> list[str]:
    cleaned = [segment.strip() for segment in notes.replace("\n", ". ").split(".") if segment.strip()]
    return cleaned[:3]


def summarize_csv_text(csv_text: str) -> str:
    if not csv_text.strip():
        return "No CSV summary supplied."
    reader = csv.DictReader(StringIO(csv_text.strip()))
    rows = list(reader)
    if not rows:
        return "CSV adapter found headers but no rows."
    sample = rows[0]
    keys = ", ".join(sample.keys())
    values = ", ".join(f"{key}={value}" for key, value in sample.items())
    return f"CSV adapter found {len(rows)} rows with columns [{keys}]. First row: {values}."


def _csv_metrics(csv_text: str) -> list[str]:
    if not csv_text.strip():
        return []
    reader = csv.DictReader(StringIO(csv_text.strip()))
    rows = list(reader)
    if not rows:
        return ["0 rows"]
    numeric_columns = [
        column
        for column in rows[0].keys()
        if all(str(row.get(column, "")).replace(".", "", 1).replace("-", "", 1).isdigit() for row in rows[: min(5, len(rows))])
    ]
    return [
        f"{len(rows)} rows",
        f"{len(rows[0].keys())} columns",
        f"Numeric columns: {', '.join(numeric_columns) if numeric_columns else 'none'}",
    ]


def _csv_signals(csv_text: str) -> list[str]:
    if not csv_text.strip():
        return []
    lowered = csv_text.lower()
    signals: list[str] = []
    if any(token in lowered for token in ["score", "risk", "metric", "skill", "coverage"]):
        signals.append("Contains metrics that can support a promote/hold decision.")
    if any(token in lowered for token in ["regime", "segment", "team", "owner", "symbol"]):
        signals.append("Contains grouping fields that can shape comparisons or rollout slices.")
    return signals or ["CSV rows are available, but the signal is mostly descriptive rather than decision-oriented."]


def _csv_highlights(csv_text: str) -> list[str]:
    if not csv_text.strip():
        return []
    return [line.strip() for line in csv_text.strip().splitlines()[1:4] if line.strip()]


def _diff_file_list(diff_text: str) -> list[str]:
    files: list[str] = []
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            if len(parts) >= 4:
                files.append(parts[2].removeprefix("a/"))
    return files[:4]


def _diff_metrics(diff_text: str) -> list[str]:
    lines = [line for line in diff_text.splitlines() if line.strip()]
    if not lines:
        return []
    files = _diff_file_list(diff_text)
    additions = sum(1 for line in lines if line.startswith("+") and not line.startswith("+++"))
    deletions = sum(1 for line in lines if line.startswith("-") and not line.startswith("---"))
    return [
        f"{len(files) or 1} file scopes",
        f"{additions} additions",
        f"{deletions} deletions",
    ]


def _diff_highlights(diff_text: str) -> list[str]:
    return [line.strip() for line in diff_text.splitlines() if line.strip()][:4]


def _diff_signals(diff_text: str) -> list[str]:
    lowered = diff_text.lower()
    signals: list[str] = []
    files = _diff_file_list(diff_text)
    if files:
        signals.append(f"Touched files: {', '.join(files)}.")
    if any(token in lowered for token in ["readme", "launcher", "docs"]):
        signals.append("Includes story or documentation work.")
    if any(token in lowered for token in ["test", "pytest", "validate"]):
        signals.append("Touches validation or test-facing behavior.")
    if any(token in lowered for token in ["app.py", "ui.py", "badge", "gallery", "panel"]):
        signals.append("Likely changes browser-facing product presentation.")
    return signals or ["Diff is present, but change themes are still broad."]


def build_source_digest(notes: str, diff_text: str, csv_text: str) -> tuple[str, list[str], list[str]]:
    parts = []
    digest = []
    adapters_used: list[str] = []
    if notes.strip():
        adapters_used.append("notes")
        parts.append(f"Notes: {fill(notes.strip(), width=88)}")
        digest.append(summarize_notes(notes))
    if diff_text.strip():
        adapters_used.append("diff")
        summary = summarize_diff(diff_text)
        parts.append(summary)
        digest.append(summary)
    if csv_text.strip():
        adapters_used.append("csv")
        summary = summarize_csv_text(csv_text)
        parts.append(summary)
        digest.append(summary)
    if not digest:
        digest.append("Prompt-only run with no adapter inputs.")
    return "\n".join(parts), adapters_used, digest


def normalized_inputs(notes: str, diff_text: str, csv_text: str) -> list[NormalizedInput]:
    items: list[NormalizedInput] = []
    if notes.strip():
        cleaned = " ".join(notes.split())
        items.append(
            NormalizedInput(
                source="Notes adapter",
                summary=f"{len(cleaned.split())} words of stakeholder context normalized into scope constraints and intent.",
                evidence=(cleaned[:180] + "...") if len(cleaned) > 180 else cleaned,
                recommended_use="Carry this into assumptions, stakeholder language, and scope guardrails.",
                signals=_notes_signals(notes),
                metrics=_notes_metrics(notes),
                highlights=_notes_highlights(notes),
            )
        )
    if diff_text.strip():
        items.append(
            NormalizedInput(
                source="Diff adapter",
                summary=summarize_diff(diff_text),
                evidence="\n".join(line for line in diff_text.splitlines()[:5] if line.strip()) or "Diff summary only.",
                recommended_use="Use this to sharpen reviewer guidance, regression risk, and file-level next steps.",
                signals=_diff_signals(diff_text),
                metrics=_diff_metrics(diff_text),
                highlights=_diff_highlights(diff_text),
            )
        )
    if csv_text.strip():
        items.append(
            NormalizedInput(
                source="CSV adapter",
                summary=summarize_csv_text(csv_text),
                evidence="\n".join(csv_text.strip().splitlines()[:4]),
                recommended_use="Use this to support success criteria, evidence quality, and promotion or hold decisions.",
                signals=_csv_signals(csv_text),
                metrics=_csv_metrics(csv_text),
                highlights=_csv_highlights(csv_text),
            )
        )
    if not items:
        items.append(
            NormalizedInput(
                source="Prompt-only run",
                summary="No adapter inputs supplied; the task prompt is acting as the only structured planning artifact.",
                evidence="Add notes, a diff, or a CSV summary when you need stronger evidence shaping.",
                recommended_use="Use this for fast ideation, then add adapters before final export or promotion.",
                signals=["No structured adapters yet."],
                metrics=["0 adapters"],
                highlights=["Prompt-only planning run."],
            )
        )
    return items


def _ensure_export_store() -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _export_dir(run_id: str) -> Path:
    _ensure_export_store()
    target = EXPORTS_DIR / run_id
    target.mkdir(parents=True, exist_ok=True)
    return target


def _adapter_evidence_markdown(normalized_inputs: list[NormalizedInput]) -> str:
    blocks = ["# Adapter Evidence", ""]
    for item in normalized_inputs:
        blocks.extend(
            [
                f"## {item.source}",
                item.summary,
                "",
                f"Evidence: {item.evidence}",
                f"Recommended use: {item.recommended_use}",
                f"Metrics: {', '.join(item.metrics) if item.metrics else 'n/a'}",
                f"Signals: {', '.join(item.signals) if item.signals else 'n/a'}",
                f"Highlights: {', '.join(item.highlights) if item.highlights else 'n/a'}",
                "",
            ]
        )
    return "\n".join(blocks)


def _ownership_markdown(ownership_plan: list[OwnershipItem]) -> str:
    lines = ["# Ownership Plan", ""]
    for item in ownership_plan:
        lines.append(f"- {item.owner}: {item.responsibility} ({item.trigger})")
    return "\n".join(lines)


def _next_actions_markdown(run: AgentRun) -> str:
    lines = [
        "# Next Actions",
        "",
        f"Primary next action: {run.next_action}",
        "",
        "## Milestones",
        *[f"- {item}" for item in run.milestones],
        "",
        "## Open Questions",
        *[f"- {item}" for item in run.open_questions],
        "",
        "## Ownership",
        *[f"- {item.owner}: {item.responsibility} ({item.trigger})" for item in run.ownership_plan],
    ]
    return "\n".join(lines)


def persist_export_pack(run: AgentRun) -> list[dict[str, str]]:
    export_dir = _export_dir(run.run_id)
    markdown_path = export_dir / "brief-pack.md"
    json_path = export_dir / "brief-pack.json"
    adapter_path = export_dir / "adapter-evidence.md"
    ownership_path = export_dir / "ownership-plan.md"
    actions_path = export_dir / "next-actions.md"
    summary_path = export_dir / "summary.txt"
    manifest_path = export_dir / "manifest.json"
    archive_path = export_dir / "brief-pack.zip"

    manifest = [
        {"asset": "Brief pack", "purpose": "Polished execution brief for human review and handoff.", "filename": markdown_path.name, "path": str(markdown_path)},
        {"asset": "Structured bundle", "purpose": "Schema-stable JSON bundle for downstream reuse.", "filename": json_path.name, "path": str(json_path)},
        {"asset": "Adapter evidence", "purpose": "Show normalized notes, diff, and CSV evidence before routing.", "filename": adapter_path.name, "path": str(adapter_path)},
        {"asset": "Ownership plan", "purpose": "Turn the brief into named owners and triggers.", "filename": ownership_path.name, "path": str(ownership_path)},
        {"asset": "Next actions", "purpose": "Capture milestones, questions, and the immediate next move.", "filename": actions_path.name, "path": str(actions_path)},
        {"asset": "Run summary", "purpose": "Quick skim version of the current run.", "filename": summary_path.name, "path": str(summary_path)},
    ]
    run.export_manifest = manifest

    markdown_path.write_text(run.as_markdown(), encoding="utf-8")
    json_path.write_text(json.dumps(run.as_export_bundle(), indent=2), encoding="utf-8")
    adapter_path.write_text(_adapter_evidence_markdown(run.normalized_inputs), encoding="utf-8")
    ownership_path.write_text(_ownership_markdown(run.ownership_plan), encoding="utf-8")
    actions_path.write_text(_next_actions_markdown(run), encoding="utf-8")
    summary_path.write_text(f"{run.summary}\n\nNext action: {run.next_action}\n", encoding="utf-8")

    archive_buffer = BytesIO()
    with ZipFile(archive_buffer, "w", compression=ZIP_DEFLATED) as bundle:
        for entry in manifest:
            file_path = export_dir / entry["filename"]
            bundle.write(file_path, arcname=entry["filename"])
    archive_path.write_bytes(archive_buffer.getvalue())

    manifest.append(
        {
            "asset": "Packaged archive",
            "purpose": "Single-file handoff bundle for sharing the full run pack.",
            "filename": archive_path.name,
            "path": str(archive_path),
        }
    )
    run.export_manifest = manifest
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def _tool_context(selected_tools: list[str] | None) -> str:
    if not selected_tools:
        return ""
    return "\n".join(f"- {tool}: {SAFE_TOOL_ADAPTERS[tool]}" for tool in selected_tools if tool in SAFE_TOOL_ADAPTERS)


def _keywords(task: str, memory: str) -> list[str]:
    tokens = []
    for raw in f"{task} {memory}".replace(",", " ").split():
        token = raw.strip().lower()
        if len(token) >= 4 and token not in tokens:
            tokens.append(token)
    return tokens[:6]


def _assumptions_for_run(task: str, memory: str, workspace_type: str, adapters_used: list[str]) -> list[str]:
    assumptions = [
        "The default path stays local-first and deterministic.",
        f"The primary output should be a {workspace_type.lower()} brief that is ready to export without cleanup.",
        "The strongest next step is the smallest artifact that proves value visibly.",
    ]
    if memory.strip():
        assumptions.append(f"Persistent constraint: {fill(memory.strip(), width=88)}")
    if adapters_used:
        assumptions.append(f"Adapter evidence available: {', '.join(adapters_used)}.")
    return assumptions


def _dependencies_for_run(workspace_type: str, adapters_used: list[str], selected_tools: list[str] | None) -> list[str]:
    dependencies = [
        "Keep the brief export schema stable between local-first and provider-backed runs.",
        "Tie the final recommendation to one visible artifact and one validation path.",
        f"Honor the {workspace_type.lower()} deliverables before optional upgrades expand scope.",
    ]
    if "diff" not in adapters_used and workspace_type == "PR planning":
        dependencies.append("A pasted diff is still needed before the brief can claim file-level reviewer precision.")
    if "csv" in adapters_used:
        dependencies.append("Carry the metrics table into the final promote, hold, or reframe decision.")
    if selected_tools:
        dependencies.append("Mirror the enabled tool adapters inside the README and validation follow-through.")
    return dependencies


def _risks_for_run(workspace_type: str, adapters_used: list[str], selected_tools: list[str] | None) -> list[str]:
    risks = [
        "A polished brief can still drift if validation checks are not explicit.",
        "Optional provider paths can overshadow the local-first story if they are mixed into the default narrative.",
    ]
    if workspace_type in {"Experiment review", "Model audit"} and "csv" not in adapters_used:
        risks.append("Metrics evidence is thin without a CSV adapter, so promotion claims could stay subjective.")
    if "diff" not in adapters_used and workspace_type == "PR planning":
        risks.append("PR planning without a diff adapter weakens file-level reviewer guidance.")
    if not selected_tools:
        risks.append("No safe tool adapters were enabled, so README and validation follow-through may be missed.")
    return risks


def _milestones_for_run(workspace_type: str) -> list[str]:
    workspace = WORKSPACE_TYPES[workspace_type]
    milestones = [f"Lock {item.lower()}." for item in workspace["deliverables"]]
    milestones.append("Package the final brief into a clean export pack.")
    return milestones


def _open_questions_for_run(task: str, adapters_used: list[str], source_digest: str) -> list[str]:
    questions = [
        "What single artifact should a reviewer or hiring manager open first?",
        "Which validation step must pass before the optional upgrades are even discussed?",
    ]
    if "diff" not in adapters_used:
        questions.append("Would a pasted diff sharpen the implementation risk readout?")
    if "csv" not in adapters_used:
        questions.append("Would a small metrics table make the evidence path more concrete?")
    if not source_digest.strip():
        questions.append(f"What extra context would make '{task}' easier to scope in one pass?")
    return questions


def _ownership_plan(workspace_type: str, adapters_used: list[str], selected_tools: list[str] | None) -> list[OwnershipItem]:
    tool_suffix = " with README and validation follow-through" if selected_tools else ""
    plan = [
        OwnershipItem(
            owner="Research lead",
            responsibility="Lock the user story, artifact order, and scope guardrails before implementation expands.",
            trigger="Before the first implementation slice starts.",
        ),
        OwnershipItem(
            owner="Implementation owner",
            responsibility="Ship the smallest visible artifact first and keep optional upgrades behind explicit gates.",
            trigger="As soon as the brief converts into code or content work.",
        ),
        OwnershipItem(
            owner="Reviewer",
            responsibility=f"Confirm the export pack and smoke path tell the same story{tool_suffix}.",
            trigger="Before promotion, release, or portfolio refresh.",
        ),
    ]
    if "csv" in adapters_used:
        plan.append(
            OwnershipItem(
                owner="Evidence owner",
                responsibility="Verify that the metrics summary supports the recommendation and does not overclaim.",
                trigger="Whenever a CSV adapter is present or a promotion decision is being made.",
            )
        )
    return plan


def _critique_rounds(workspace_type: str) -> list[CritiqueRound]:
    return [
        CritiqueRound(
            reviewer="Data analyst",
            target="Research agent",
            concern="Scope is useful, but success criteria need one measurable proof path.",
            resolution="Tie the brief to one visible artifact, one smoke test, and one acceptance claim.",
        ),
        CritiqueRound(
            reviewer="Coding agent",
            target="Data analyst",
            concern="The evidence readout is credible, but it still needs a smallest runnable slice.",
            resolution="Sequence the work so the exported brief and validation path land before optional upgrades.",
        ),
        CritiqueRound(
            reviewer="Report writer",
            target="Coding agent",
            concern="Implementation notes alone do not help a teammate act immediately.",
            resolution=f"End the {workspace_type.lower()} with milestones, risks, and a single explicit next action.",
        ),
    ]


def _local_step(name: str, focus: str, task: str, memory: str, context: str, checklist: list[str], handoff: str) -> AgentStep:
    tokens = ", ".join(_keywords(task, memory)) or "scope, value, validation"
    output = (
        f"{focus} for this run should center on {tokens}. "
        f"Use the workspace evidence to keep the brief local-first, measurable, and easy to validate."
    )
    if context:
        output += f" Prior context: {fill(context, width=88)}"
    return AgentStep(name=name, focus=focus, output=output, checklist=checklist, next_handoff=handoff)


def _agent_step(
    name: str,
    role: str,
    focus: str,
    task: str,
    memory: str,
    context: str,
    checklist: list[str],
    handoff: str,
) -> AgentStep:
    generated = call_openai(role, task, context=f"Memory:\n{memory}\n\nContext:\n{context}")
    if generated:
        return AgentStep(name=name, focus=focus, output=generated.strip(), checklist=checklist, next_handoff=handoff)
    return _local_step(name, focus, task, memory, context, checklist, handoff)


def _workspace_artifacts(
    workspace_type: str,
    task: str,
    memory: str,
    source_digest: str,
    selected_tools: list[str] | None,
    assumptions: list[str],
    dependencies: list[str],
    risks: list[str],
    milestones: list[str],
    open_questions: list[str],
    normalized_adapter_inputs: list[NormalizedInput],
    ownership_plan: list[OwnershipItem],
) -> list[AgentArtifact]:
    workspace = WORKSPACE_TYPES[workspace_type]
    tools = [tool for tool in (selected_tools or []) if tool in SAFE_TOOL_ADAPTERS]
    artifacts = [
        AgentArtifact(
            title="Execution brief",
            summary=workspace["headline"],
            bullet_points=[
                f"Task: {task}",
                f"Primary constraint: {memory or 'Keep scope tight and validation visible.'}",
                f"Local evidence: {source_digest or 'No extra adapter input supplied; use the task prompt as the source of truth.'}",
            ],
        ),
        AgentArtifact(
            title="Assumptions",
            summary="Make the default delivery assumptions explicit so the brief stays decision complete.",
            bullet_points=assumptions,
        ),
        AgentArtifact(
            title="Dependency map",
            summary="Call out what the brief depends on before implementation or promotion starts.",
            bullet_points=dependencies,
        ),
        AgentArtifact(
            title="Risk register",
            summary="Name the delivery and story risks before implementation starts.",
            bullet_points=risks,
        ),
        AgentArtifact(
            title="Milestone plan",
            summary="Break the work into the next reviewable slices.",
            bullet_points=milestones,
        ),
        AgentArtifact(
            title="Open questions",
            summary="Capture the questions that would most change scope or validation quality.",
            bullet_points=open_questions,
        ),
        AgentArtifact(
            title="Normalized input brief",
            summary="Show how notes, diffs, and CSV summaries were cleaned before role routing starts.",
            bullet_points=[
                f"{item.source}: {item.summary} | Use: {item.recommended_use}"
                for item in normalized_adapter_inputs
            ],
        ),
        AgentArtifact(
            title="Next-step ownership",
            summary="Turn the brief into named ownership instead of a generic task list.",
            bullet_points=[
                f"{item.owner}: {item.responsibility} ({item.trigger})"
                for item in ownership_plan
            ],
        ),
    ]
    if workspace_type == "Roadmap builder":
        artifacts.append(
            AgentArtifact(
                title="Phase roadmap",
                summary="Stage the work into scoped, reviewable milestones.",
                bullet_points=["Phase 1: prove the user-facing workflow", "Phase 2: tighten validation and artifacts", "Phase 3: add optional upgrades only after the default path lands"],
            )
        )
    elif workspace_type == "Experiment review":
        artifacts.append(
            AgentArtifact(
                title="Experiment verdict",
                summary="Separate evidence, gaps, and the best next experiment.",
                bullet_points=["Name the best metric or artifact first", "Call out whether the current story is promotable", "End with one next experiment instead of a vague backlog"],
            )
        )
    elif workspace_type == "PR planning":
        artifacts.append(
            AgentArtifact(
                title="Reviewer checklist",
                summary="Make the code review path explicit before implementation starts.",
                bullet_points=["Protect public entrypoints", "Check artifact compatibility", "Keep one section for regressions and one for missing tests"],
            )
        )
    elif workspace_type == "Model audit":
        artifacts.append(
            AgentArtifact(
                title="Promotion decision",
                summary="Treat honesty as a feature, not a fallback.",
                bullet_points=["State what the default runtime can really claim", "Highlight where optional upgrades change the story", "Choose promote, hold, or reframe with reasons"],
            )
        )
    else:
        artifacts.append(
            AgentArtifact(
                title="Milestone plan",
                summary="Translate the brief into the next visible delivery slice.",
                bullet_points=["Lock the flagship demo path", "Surface the core artifact or export", "Keep the README and launcher in sync with the shipped behavior"],
            )
        )
    if tools:
        artifacts.append(
            AgentArtifact(
                title="Enabled tool adapters",
                summary="Reusable helpers selected for this run.",
                bullet_points=[f"{tool}: {SAFE_TOOL_ADAPTERS[tool]}" for tool in tools],
            )
        )
    return artifacts


def _critique_for_run(workspace_type: str, adapters_used: list[str], artifacts: list[AgentArtifact]) -> list[str]:
    critique = [
        f"Strongest default: {workspace_type.lower()} now produces a reusable decision brief instead of only role summaries.",
        f"Adapters used: {', '.join(adapters_used) if adapters_used else 'task prompt only'}",
        f"Export readiness: {len(artifacts)} artifact sections can be carried into implementation or review.",
    ]
    if "diff" not in adapters_used:
        critique.append("If a code change is involved, add a diff adapter next so the brief can speak to exact file-level risk.")
    if "csv" not in adapters_used and workspace_type in {"Experiment review", "Model audit"}:
        critique.append("A small metrics table would sharpen the evidence path for this review.")
    return critique


def compare_runs(current: dict, previous: dict | None) -> str:
    if not previous:
        return "No previous run to compare yet."
    current_artifacts = {item["title"] for item in current.get("artifacts", [])}
    previous_artifacts = {item["title"] for item in previous.get("artifacts", [])}
    added = sorted(current_artifacts - previous_artifacts)
    removed = sorted(previous_artifacts - current_artifacts)
    changes = []
    if current.get("workspace_type") != previous.get("workspace_type"):
        changes.append(f"Workspace: {previous.get('workspace_type', 'unknown')} -> {current.get('workspace_type', 'unknown')}")
    current_adapters = ", ".join(current.get("adapters_used", [])) or "prompt only"
    previous_adapters = ", ".join(previous.get("adapters_used", [])) or "prompt only"
    if current_adapters != previous_adapters:
        changes.append(f"Adapters: {previous_adapters} -> {current_adapters}")
    if added:
        changes.append(f"Added artifacts: {', '.join(added)}")
    if removed:
        changes.append(f"Removed artifacts: {', '.join(removed)}")
    if current.get("next_action") != previous.get("next_action"):
        changes.append("Next action changed.")
    if len(current.get("ownership_plan", [])) != len(previous.get("ownership_plan", [])):
        changes.append("Ownership plan changed.")
    if len(current.get("normalized_inputs", [])) != len(previous.get("normalized_inputs", [])):
        changes.append("Normalized adapter evidence changed.")
    if not changes:
        changes.append("Structure stayed stable; compare the summary and critique for scope or emphasis changes.")
    return " | ".join(changes)


def compare_runs_structured(current: dict, previous: dict | None) -> dict[str, object]:
    if not previous:
        return {
            "summary": "No previous run to compare yet.",
            "workspace_changed": False,
            "adapters_changed": False,
            "added_artifacts": [],
            "removed_artifacts": [],
            "export_asset_delta": {"added": [], "removed": []},
            "ownership_delta": 0,
            "normalized_input_delta": 0,
            "step_delta": 0,
            "dependencies_changed": False,
            "assumption_delta": {"added": [], "removed": []},
            "risk_delta": {"added": [], "removed": []},
            "milestone_delta": {"added": [], "removed": []},
            "open_question_delta": {"added": [], "removed": []},
            "dependency_delta": {"added": [], "removed": []},
            "normalized_source_delta": {"added": [], "removed": []},
            "ownership_delta_detail": {"added": [], "removed": []},
        }
    current_artifacts = {item["title"] for item in current.get("artifacts", [])}
    previous_artifacts = {item["title"] for item in previous.get("artifacts", [])}
    current_adapters = current.get("adapters_used", [])
    previous_adapters = previous.get("adapters_used", [])
    current_assumptions = set(current.get("assumptions", []))
    previous_assumptions = set(previous.get("assumptions", []))
    current_risks = set(current.get("risks", []))
    previous_risks = set(previous.get("risks", []))
    current_milestones = set(current.get("milestones", []))
    previous_milestones = set(previous.get("milestones", []))
    current_questions = set(current.get("open_questions", []))
    previous_questions = set(previous.get("open_questions", []))
    current_dependencies = set(current.get("dependencies", []))
    previous_dependencies = set(previous.get("dependencies", []))
    current_sources = {item.get("source", "") for item in current.get("normalized_inputs", [])}
    previous_sources = {item.get("source", "") for item in previous.get("normalized_inputs", [])}
    current_owners = {f"{item.get('owner', '')}: {item.get('responsibility', '')}" for item in current.get("ownership_plan", [])}
    previous_owners = {f"{item.get('owner', '')}: {item.get('responsibility', '')}" for item in previous.get("ownership_plan", [])}
    current_exports = {item.get("filename", "") for item in current.get("export_manifest", [])}
    previous_exports = {item.get("filename", "") for item in previous.get("export_manifest", [])}
    return {
        "summary": compare_runs(current, previous),
        "current_run_id": current.get("run_id", ""),
        "previous_run_id": previous.get("run_id", ""),
        "workspace_changed": current.get("workspace_type") != previous.get("workspace_type"),
        "adapters_changed": current_adapters != previous_adapters,
        "added_artifacts": sorted(current_artifacts - previous_artifacts),
        "removed_artifacts": sorted(previous_artifacts - current_artifacts),
        "export_asset_delta": {"added": sorted(current_exports - previous_exports), "removed": sorted(previous_exports - current_exports)},
        "ownership_delta": len(current.get("ownership_plan", [])) - len(previous.get("ownership_plan", [])),
        "normalized_input_delta": len(current.get("normalized_inputs", [])) - len(previous.get("normalized_inputs", [])),
        "step_delta": len(current.get("steps", [])) - len(previous.get("steps", [])),
        "dependencies_changed": current.get("dependencies", []) != previous.get("dependencies", []),
        "assumption_delta": {"added": sorted(current_assumptions - previous_assumptions), "removed": sorted(previous_assumptions - current_assumptions)},
        "risk_delta": {"added": sorted(current_risks - previous_risks), "removed": sorted(previous_risks - current_risks)},
        "milestone_delta": {"added": sorted(current_milestones - previous_milestones), "removed": sorted(previous_milestones - current_milestones)},
        "open_question_delta": {"added": sorted(current_questions - previous_questions), "removed": sorted(previous_questions - current_questions)},
        "dependency_delta": {"added": sorted(current_dependencies - previous_dependencies), "removed": sorted(previous_dependencies - current_dependencies)},
        "normalized_source_delta": {"added": sorted(current_sources - previous_sources), "removed": sorted(previous_sources - current_sources)},
        "ownership_delta_detail": {"added": sorted(current_owners - previous_owners), "removed": sorted(previous_owners - current_owners)},
        "current_adapters": ", ".join(current_adapters) or "prompt only",
        "previous_adapters": ", ".join(previous_adapters) or "prompt only",
        "current_artifact_count": len(current.get("artifacts", [])),
        "previous_artifact_count": len(previous.get("artifacts", [])),
    }


def run_agents(
    task: str,
    memory: str = "",
    *,
    workspace_type: str = "Project kickoff",
    selected_tools: list[str] | None = None,
    notes: str = "",
    diff_text: str = "",
    csv_text: str = "",
) -> AgentRun:
    task = task.strip()
    memory = memory.strip()
    workspace_type = workspace_type if workspace_type in WORKSPACE_TYPES else "Project kickoff"
    adapter_context = _tool_context(selected_tools)
    source_digest, adapters_used, adapter_digest = build_source_digest(notes, diff_text, csv_text)
    normalized_adapter_inputs = normalized_inputs(notes, diff_text, csv_text)
    combined_context = "\n".join(part for part in [adapter_context, source_digest] if part.strip())
    assumptions = _assumptions_for_run(task, memory, workspace_type, adapters_used)
    dependencies = _dependencies_for_run(workspace_type, adapters_used, selected_tools)
    risks = _risks_for_run(workspace_type, adapters_used, selected_tools)
    milestones = _milestones_for_run(workspace_type)
    open_questions = _open_questions_for_run(task, adapters_used, source_digest)
    ownership_plan = _ownership_plan(workspace_type, adapters_used, selected_tools)

    research = _agent_step(
        name="Research agent",
        role=AGENT_REGISTRY["Research agent"]["role"],
        focus=AGENT_REGISTRY["Research agent"]["focus"],
        task=task,
        memory=memory,
        context=combined_context,
        checklist=[
            "Define the user and delivery artifact.",
            "List the external inputs or datasets needed.",
            "Name the main risks before implementation.",
        ],
        handoff="Provide a scoped brief and constraints to the data analyst.",
    )
    data = _agent_step(
        name="Data analyst",
        role=AGENT_REGISTRY["Data analyst"]["role"],
        focus=AGENT_REGISTRY["Data analyst"]["focus"],
        task=task,
        memory=memory,
        context=f"{combined_context}\n\n{research.output}",
        checklist=[
            "Pick one to three success metrics.",
            "Define a validation dataset or sample set.",
            "Call out likely failure segments or edge cases.",
        ],
        handoff="Send success criteria and risks to the coding agent.",
    )
    coding = _agent_step(
        name="Coding agent",
        role=AGENT_REGISTRY["Coding agent"]["role"],
        focus=AGENT_REGISTRY["Coding agent"]["focus"],
        task=task,
        memory=memory,
        context=f"{research.output}\n\n{data.output}",
        checklist=[
            "Choose the smallest runnable deliverable.",
            "Keep provider calls isolated behind helpers.",
            "Define validation commands or smoke tests.",
        ],
        handoff="Pass implementation shape and validation plan to the report writer.",
    )
    report = _agent_step(
        name="Report writer",
        role=AGENT_REGISTRY["Report writer"]["role"],
        focus=AGENT_REGISTRY["Report writer"]["focus"],
        task=task,
        memory=memory,
        context=f"{research.output}\n\n{data.output}\n\n{coding.output}",
        checklist=[
            "Summarize what will be built now.",
            "List what remains optional or advanced.",
            "End with a single next action.",
        ],
        handoff="Package the run as a brief that can be exported or revisited.",
    )

    critique_rounds = _critique_rounds(workspace_type)
    artifacts = _workspace_artifacts(
        workspace_type,
        task,
        memory,
        source_digest,
        selected_tools,
        assumptions,
        dependencies,
        risks,
        milestones,
        open_questions,
        normalized_adapter_inputs,
        ownership_plan,
    )
    critique = _critique_for_run(workspace_type, adapters_used, artifacts)
    summary = (
        f"{workspace_type} mode turns the task into a decision-support execution brief with {len(artifacts)} reusable sections, "
        f"keeps the default path local-first, and makes the next implementation slice easier to validate."
    )
    next_action = "Implement the smallest exported artifact first, then widen scope only after the smoke path is stable."
    run = AgentRun(
        run_id=uuid4().hex[:12],
        created_at=datetime.now().isoformat(),
        workspace_type=workspace_type,
        summary=summary,
        next_action=next_action,
        steps=[research, data, coding, report],
        artifacts=artifacts,
        critique=critique,
        adapters_used=adapters_used,
        assumptions=assumptions,
        dependencies=dependencies,
        risks=risks,
        milestones=milestones,
        open_questions=open_questions,
        adapter_digest=adapter_digest,
        critique_rounds=critique_rounds,
        normalized_inputs=normalized_adapter_inputs,
        ownership_plan=ownership_plan,
    )
    run.export_manifest = persist_export_pack(run)
    return run
