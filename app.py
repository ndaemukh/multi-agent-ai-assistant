from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path
from urllib.parse import quote

PROJECT_ROOT = Path(__file__).resolve().parent
ROOT_DIR = PROJECT_ROOT.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from common.html_ui import (  # noqa: E402
    article_card,
    asset_url,
    button_link,
    bullet_list,
    escape_html,
    form_input,
    hero,
    inline_pills,
    key_value_list,
    message,
    metric_grid,
    multi_checkbox_input,
    panel,
    raw_html,
    section,
    select_input,
    serve_app,
    submit_button,
    textarea_input,
)
from helpers import (  # noqa: E402
    SAMPLE_WORKSPACES,
    SAFE_TOOL_ADAPTERS,
    WORKSPACE_TYPES,
    AgentArtifact,
    AgentRun,
    AgentStep,
    CritiqueRound,
    NormalizedInput,
    OwnershipItem,
    compare_runs,
    compare_runs_structured,
    load_saved_runs,
    run_agents,
    save_runs,
)


def _load_sample(sample_name: str) -> dict[str, str]:
    return SAMPLE_WORKSPACES[sample_name]


def _hydrate_run(item: dict) -> AgentRun:
    return AgentRun(
        run_id=item.get("run_id", "legacy-run"),
        created_at=item.get("created_at", "legacy"),
        workspace_type=item["workspace_type"],
        summary=item["summary"],
        next_action=item["next_action"],
        steps=[AgentStep(**step) for step in item["steps"]],
        artifacts=[AgentArtifact(**artifact) for artifact in item["artifacts"]],
        critique=item["critique"],
        adapters_used=item.get("adapters_used", []),
        assumptions=item.get("assumptions", []),
        dependencies=item.get("dependencies", []),
        risks=item.get("risks", []),
        milestones=item.get("milestones", []),
        open_questions=item.get("open_questions", []),
        adapter_digest=item.get("adapter_digest", []),
        critique_rounds=[CritiqueRound(**round_item) for round_item in item.get("critique_rounds", [])],
        normalized_inputs=[NormalizedInput(**payload) for payload in item.get("normalized_inputs", [])],
        ownership_plan=[OwnershipItem(**payload) for payload in item.get("ownership_plan", [])],
        export_manifest=item.get("export_manifest", []),
    )


def _run_key(item: dict, index: int) -> str:
    return str(item.get("run_id") or f"legacy-{index}")


def _run_label(item: dict, index: int) -> str:
    created_at = str(item.get("created_at", "legacy"))
    created_label = created_at[:16] if created_at != "legacy" else "legacy run"
    return f"Run {index}: {item.get('workspace_type', 'unknown')} ({created_label})"


def _history_index(history: list[dict]) -> dict[str, dict]:
    return {_run_key(item, index): item for index, item in enumerate(history, start=1)}


def _comparison_picker(history: list[dict], left_key: str, right_key: str) -> str:
    options = []
    for index, item in enumerate(history[:8], start=1):
        key = _run_key(item, index)
        label = _run_label(item, index)
        selected_left = " selected" if key == left_key else ""
        selected_right = " selected" if key == right_key else ""
        options.append((key, label, selected_left, selected_right))
    if not options:
        return message("info", "Run the workspace at least twice before comparing saved briefs.")
    left_options = "".join(f'<option value="{escape_html(key)}"{selected}>{escape_html(label)}</option>' for key, label, selected, _ in options)
    right_options = "".join(f'<option value="{escape_html(key)}"{selected}>{escape_html(label)}</option>' for key, label, _, selected in options)
    return raw_html(
        f"""
        <form method="get">
          <label for="compare_left">Current run</label>
          <select id="compare_left" name="compare_left">{left_options}</select>
          <label for="compare_right">Compare against</label>
          <select id="compare_right" name="compare_right">{right_options}</select>
          <div class="button-row"><button type="submit">Compare saved runs</button></div>
        </form>
        """
    )


def render_request(context) -> str:
    history = load_saved_runs()
    history_map = _history_index(history)
    sample_name = context.value("sample_name", next(iter(SAMPLE_WORKSPACES)))
    sample = _load_sample(sample_name)
    workspace_type = context.value("workspace_type", sample["workspace_type"])
    task = context.value("task_input", sample["task"])
    memory = context.value("memory_input", sample["memory"])
    notes = context.value("notes_input", sample["notes"])
    diff_text = context.value("diff_input", sample["diff_text"])
    csv_text = context.value("csv_input", sample["csv_text"])
    selected_tools = context.values("selected_tools") or ["Validation checklist", "Risk register"]
    run = _hydrate_run(history[0]) if history else None
    compare_left = context.value("compare_left", _run_key(history[0], 1) if history else "")
    compare_right = context.value("compare_right", _run_key(history[1], 2) if len(history) > 1 else compare_left)

    if context.method == "POST":
        run = run_agents(
            task,
            memory,
            workspace_type=workspace_type,
            selected_tools=selected_tools,
            notes=notes,
            diff_text=diff_text,
            csv_text=csv_text,
        )
        history.insert(0, asdict(run))
        save_runs(history)
        history_map = _history_index(history)
        compare_left = _run_key(history[0], 1)
        compare_right = _run_key(history[1], 2) if len(history) > 1 else compare_left

    form_html = raw_html(
        f"""
        <form method="post">
          {select_input("sample_name", "Best demo path", list(SAMPLE_WORKSPACES), sample_name)}
          {select_input("workspace_type", "Workspace type", list(WORKSPACE_TYPES), workspace_type)}
          {multi_checkbox_input("selected_tools", "Safe tool adapters", list(SAFE_TOOL_ADAPTERS), selected_tools)}
          {textarea_input("task_input", "Task", task, rows=5)}
          {textarea_input("memory_input", "Notes carried between runs", memory, rows=6)}
          {textarea_input("notes_input", "Notes / context", notes, rows=6)}
          {textarea_input("diff_input", "Pasted diff", diff_text, rows=6)}
          {textarea_input("csv_input", "CSV summary", csv_text, rows=5)}
          <div class="button-row">{submit_button("Run workspace")}</div>
        </form>
        """
    )
    mode_body = ""
    for name, payload in WORKSPACE_TYPES.items():
        mode_body += f"<details><summary>{name}</summary><p>{payload['headline']}</p>{bullet_list(payload['deliverables'])}</details>"

    run_body = message("info", "Load a bundled workspace sample first for the strongest demo path.")
    if run is not None:
        previous = history[1] if len(history) > 1 else None
        run_body = metric_grid(
            [
                ("Workspace", run.workspace_type, "Current run"),
                ("Artifacts", len(run.artifacts), "Reusable outputs"),
                ("Agent steps", len(run.steps), "Execution handoffs"),
                ("Adapters", ", ".join(run.adapters_used) if run.adapters_used else "prompt only", "Tooling signals"),
            ]
        )
        run_body += key_value_list([("Run ID", run.run_id), ("Created at", run.created_at), ("Next action", run.next_action)])
        run_body += f"<p>{run.summary}</p>{message('success', run.next_action)}"
        if previous is not None:
            run_body += message("info", compare_runs(run.as_export_bundle(), previous))
        run_body += (
            '<div class="button-row">'
            f'<a class="button-link secondary" download="multi-agent-brief.md" href="data:text/markdown;charset=utf-8,{quote(run.as_markdown())}">Download brief pack</a>'
            f'<a class="button-link secondary" download="multi-agent-brief.json" href="data:application/json;charset=utf-8,{quote(json.dumps(run.as_export_bundle(), indent=2))}">Download JSON bundle</a>'
            "</div>"
        )
        if run.export_manifest:
            export_links = "".join(
                button_link(entry.get("filename", entry.get("asset", "artifact")), asset_url(Path(str(entry.get("path", "")))), secondary=True)
                for entry in run.export_manifest
                if Path(str(entry.get("path", ""))).exists()
            )
            if export_links:
                run_body += f'<div class="button-row">{export_links}</div>'

    brief_pack_body = ""
    if run is not None:
        brief_pack_body = raw_html('<div class="article-grid">')
        brief_pack_body += article_card("Assumptions", bullet_list(run.assumptions), eyebrow="Decision pack")
        brief_pack_body += article_card("Dependencies", bullet_list(run.dependencies), eyebrow="Delivery guardrails")
        brief_pack_body += article_card("Risks", bullet_list(run.risks), eyebrow="Risk register")
        brief_pack_body += article_card("Milestones", bullet_list(run.milestones), eyebrow="Delivery sequence")
        brief_pack_body += article_card("Open questions", bullet_list(run.open_questions), eyebrow="Scope gaps")
        brief_pack_body += raw_html("</div>")
        brief_pack_body += article_card(
            "Adapter digest",
            bullet_list(run.adapter_digest) + inline_pills(run.adapters_used or ["prompt only"]),
            eyebrow="Normalized inputs",
            note="Notes, diff, and CSV adapters are summarized before the role routing starts.",
        )
        brief_pack_body += raw_html('<div class="article-grid">')
        brief_pack_body += article_card(
            "Normalized input evidence",
            "".join(
                f"<p><strong>{item.source}</strong>: {item.summary}</p>"
                f"<p><strong>Evidence:</strong> {item.evidence}</p>"
                f"<p><strong>Use:</strong> {item.recommended_use}</p>"
                f"<p><strong>Metrics:</strong> {', '.join(item.metrics) if item.metrics else 'n/a'}</p>"
                f"<p><strong>Signals:</strong> {', '.join(item.signals) if item.signals else 'n/a'}</p>"
                f"<p><strong>Highlights:</strong> {', '.join(item.highlights) if item.highlights else 'n/a'}</p>"
                for item in run.normalized_inputs
            ),
            eyebrow="Adapter staging",
        )
        brief_pack_body += article_card(
            "Next-step ownership",
            bullet_list([f"{item.owner}: {item.responsibility} ({item.trigger})" for item in run.ownership_plan]),
            eyebrow="Execution owners",
            note="The workflow now turns the brief into explicit ownership instead of a generic checklist.",
        )
        if run.export_manifest:
            brief_pack_body += article_card(
                "Saved export pack",
                bullet_list(
                    [
                        f"{item.get('asset', 'Artifact')}: {item.get('purpose', '')} [{item.get('filename', '')}]"
                        for item in run.export_manifest
                    ]
                ),
                eyebrow="On-disk handoff",
                note="Every run now leaves behind a saved brief pack so the demo path ends with real artifacts, not only UI state.",
            )
        brief_pack_body += raw_html("</div>")
    else:
        brief_pack_body = message("info", "Run a bundled workspace to generate the assumptions, risks, milestones, and open questions pack.")

    artifact_body = ""
    if run is not None:
        artifact_body = '<div class="split-equal">'
        for artifact in run.artifacts:
            artifact_body += panel(artifact.title, f"<p>{artifact.summary}</p>{bullet_list(artifact.bullet_points)}")
        artifact_body += "</div>"
    else:
        artifact_body = message("info", "Run a workspace to generate execution artifacts, critique, and reviewer-ready exports.")

    steps_body = ""
    if run is not None:
        for step in run.steps:
            steps_body += (
                f"<details><summary>{step.name}</summary>"
                f"<p><strong>Focus:</strong> {step.focus}</p><p>{step.output}</p>"
                f"{bullet_list(step.checklist)}<p><strong>Handoff:</strong> {step.next_handoff}</p></details>"
            )
        steps_body += "<h3>Critique</h3>" + bullet_list(run.critique)
        if run.critique_rounds:
            steps_body += '<div class="article-grid">'
            for critique_round in run.critique_rounds:
                steps_body += article_card(
                    f"{critique_round.reviewer} -> {critique_round.target}",
                    f"<p><strong>Concern:</strong> {critique_round.concern}</p><p><strong>Resolution:</strong> {critique_round.resolution}</p>",
                    eyebrow="Peer critique",
                )
            steps_body += "</div>"

    history_body = ""
    for index, item in enumerate(history[1:6], start=2):
        created_label = str(item.get("created_at", "legacy"))[:16]
        history_body += (
            f"<details><summary>Run {index} | {escape_html(item['workspace_type'])} | {escape_html(created_label)}</summary>"
            f"<p>{escape_html(item['summary'])}</p></details>"
        )

    comparison_body = message("info", "Run at least twice to unlock a structured side-by-side comparison.")
    if run is not None and len(history) > 1:
        left_item = history_map.get(compare_left, history[0])
        right_item = history_map.get(compare_right, history[1])
        comparison = compare_runs_structured(left_item, right_item)
        comparison_body = raw_html('<div class="article-grid">')
        comparison_body += article_card("Comparison picker", _comparison_picker(history, compare_left, compare_right), eyebrow="Saved run history")
        comparison_body += article_card(
            "Current run",
            key_value_list(
                [
                    ("Run ID", comparison.get("current_run_id", "")),
                    ("Workspace", left_item.get("workspace_type", "unknown")),
                    ("Adapters", ", ".join(left_item.get("adapters_used", [])) or "prompt only"),
                    ("Artifacts", len(left_item.get("artifacts", []))),
                    ("Export assets", len(left_item.get("export_manifest", []))),
                    ("Next action", left_item.get("next_action", "n/a")),
                ]
            ),
            eyebrow="Latest brief",
        )
        comparison_body += article_card(
            "Previous run",
            key_value_list(
                [
                    ("Run ID", comparison.get("previous_run_id", "")),
                    ("Workspace", right_item.get("workspace_type", "unknown")),
                    ("Adapters", ", ".join(right_item.get("adapters_used", [])) or "prompt only"),
                    ("Artifacts", len(right_item.get("artifacts", []))),
                    ("Export assets", len(right_item.get("export_manifest", []))),
                    ("Next action", right_item.get("next_action", "n/a")),
                ]
            ),
            eyebrow="Baseline comparison",
        )
        comparison_body += article_card(
            "Structural delta",
            key_value_list(
                [
                    ("Summary", str(comparison["summary"])),
                    ("Workspace changed", "Yes" if comparison["workspace_changed"] else "No"),
                    ("Adapters changed", "Yes" if comparison["adapters_changed"] else "No"),
                    ("Dependencies changed", "Yes" if comparison["dependencies_changed"] else "No"),
                    ("Artifact count", f"{comparison['previous_artifact_count']} -> {comparison['current_artifact_count']}"),
                    ("Ownership delta", comparison["ownership_delta"]),
                    ("Normalized input delta", comparison["normalized_input_delta"]),
                ]
            )
            + bullet_list(
                [
                    f"Added artifacts: {', '.join(comparison['added_artifacts'])}" if comparison["added_artifacts"] else "Added artifacts: none",
                    f"Removed artifacts: {', '.join(comparison['removed_artifacts'])}" if comparison["removed_artifacts"] else "Removed artifacts: none",
                    f"Adapters: {comparison['previous_adapters']} -> {comparison['current_adapters']}",
                ]
            ),
            eyebrow="Change summary",
            note="This keeps reruns readable without forcing teammates to compare raw JSON payloads by hand.",
        )
        comparison_body += article_card(
            "Section deltas",
            bullet_list(
                [
                    f"Assumptions added: {', '.join(comparison['assumption_delta']['added'])}" if comparison["assumption_delta"]["added"] else "Assumptions added: none",
                    f"Risks added: {', '.join(comparison['risk_delta']['added'])}" if comparison["risk_delta"]["added"] else "Risks added: none",
                    f"Dependencies added: {', '.join(comparison['dependency_delta']['added'])}" if comparison["dependency_delta"]["added"] else "Dependencies added: none",
                    f"Milestones added: {', '.join(comparison['milestone_delta']['added'])}" if comparison["milestone_delta"]["added"] else "Milestones added: none",
                    f"Open questions added: {', '.join(comparison['open_question_delta']['added'])}" if comparison["open_question_delta"]["added"] else "Open questions added: none",
                    f"Normalized sources added: {', '.join(comparison['normalized_source_delta']['added'])}" if comparison["normalized_source_delta"]["added"] else "Normalized sources added: none",
                    f"Export assets added: {', '.join(comparison['export_asset_delta']['added'])}" if comparison["export_asset_delta"]["added"] else "Export assets added: none",
                ]
            ),
            eyebrow="Brief section shifts",
            note="Use this to see whether the rerun changed the actual decision pack, not just the summary text.",
        )
        comparison_body += article_card(
            "Ownership deltas",
            bullet_list(
                [
                    f"Added owners: {', '.join(comparison['ownership_delta_detail']['added'])}" if comparison["ownership_delta_detail"]["added"] else "Added owners: none",
                    f"Removed owners: {', '.join(comparison['ownership_delta_detail']['removed'])}" if comparison["ownership_delta_detail"]["removed"] else "Removed owners: none",
                ]
            ),
            eyebrow="Execution ownership",
        )
        comparison_body += raw_html("</div>")

    sample_gallery = raw_html('<div class="article-grid">')
    for name, payload in list(SAMPLE_WORKSPACES.items())[:4]:
        sample_gallery += article_card(
            name,
            f"<p>{payload['task']}</p><p><strong>Workspace:</strong> {payload['workspace_type']}</p>",
            eyebrow="Bundled scenario",
        )
    sample_gallery += raw_html("</div>")

    return "".join(
        [
            hero(
                "Applied AI",
                "Multi-Agent AI Assistant",
                "Execution-brief studio for local-first delivery planning, evidence review, PR slicing, and model audits on a plain Python HTML UI.",
                badges=["Workspace templates", "Adapter inputs", "Durable run memory", "OpenAI optional"],
                note="The strongest default path is to load a bundled sample workspace, run it, then export the resulting brief as Markdown or JSON.",
            ),
            raw_html('<div class="split">'),
            panel("Workspace builder", form_html),
            panel("Workspace modes", mode_body + run_body),
            raw_html("</div>"),
            section("Bundled scenarios", sample_gallery, "Use these samples to demo kickoff, roadmap, review, and audit flows without inventing new input on the fly."),
            section("Decision brief pack", brief_pack_body, "The strongest output is a structured execution brief with assumptions, risks, milestones, open questions, and normalized adapter evidence."),
            section("Run comparison", comparison_body, "Compare the latest brief against the previous saved run to see whether evidence, ownership, or artifact structure changed."),
            section("Execution artifacts", artifact_body),
            section("Agent handoffs", steps_body or message("info", "Run a workspace to inspect the agent handoffs and critique.")),
            section("Previous runs", history_body or message("info", "Saved runs will appear here after the first execution.")),
        ]
    )


def main() -> None:
    serve_app(title="Multi-Agent AI Assistant", render=render_request, allowed_roots=[ROOT_DIR], default_port=8616)


if __name__ == "__main__":
    main()
