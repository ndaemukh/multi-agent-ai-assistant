from pathlib import Path

from helpers import SAMPLE_WORKSPACES, compare_runs, compare_runs_structured, run_agents, summarize_csv_text, summarize_diff


def test_run_agents_builds_artifacts_for_workspace():
    sample = SAMPLE_WORKSPACES["Audit sample"]
    run = run_agents(
        sample["task"],
        sample["memory"],
        workspace_type=sample["workspace_type"],
        notes=sample["notes"],
        diff_text=sample["diff_text"],
        csv_text=sample["csv_text"],
        selected_tools=["Validation checklist"],
    )

    assert run.workspace_type == "Model audit"
    assert len(run.steps) == 4
    assert len(run.artifacts) >= 5
    assert run.run_id
    assert run.created_at
    titles = {artifact.title for artifact in run.artifacts}
    assert {"Assumptions", "Risk register", "Milestone plan", "Open questions"}.issubset(titles)
    assert run.assumptions
    assert run.dependencies
    assert run.adapter_digest
    assert run.normalized_inputs
    assert run.normalized_inputs[0].metrics
    assert run.normalized_inputs[0].signals
    assert run.normalized_inputs[0].highlights
    assert run.ownership_plan
    assert run.export_manifest
    for entry in run.export_manifest:
        assert Path(str(entry["path"])).exists()
    assert len(run.critique_rounds) >= 3
    assert run.critique


def test_summarizers_capture_diff_and_csv_input():
    assert "additions" in summarize_diff("diff --git a/a b/a\n+hello\n-world")
    assert "rows" in summarize_csv_text("symbol,score\nAAPL,0.1\nMSFT,0.2\n")


def test_compare_runs_reports_artifact_changes():
    first = run_agents("Plan a release", "Keep it local-first").as_export_bundle()
    second = run_agents("Plan a release", "Keep it local-first", workspace_type="Roadmap builder").as_export_bundle()
    result = compare_runs(second, first)
    assert isinstance(result, str)
    assert result
    structured = compare_runs_structured(second, first)
    assert "summary" in structured
    assert "added_artifacts" in structured
    assert "assumption_delta" in structured
    assert "risk_delta" in structured
    assert "normalized_source_delta" in structured
    assert "export_asset_delta" in structured
