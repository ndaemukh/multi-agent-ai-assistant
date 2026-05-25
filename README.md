# Multi-Agent AI Assistant

## Problem

Turn a raw request into an execution brief with coordinated research, engineering, analysis, and reporting outputs that feel ready for implementation or review.

## Data

- A user task prompt.
- Optional session memory, notes, pasted diffs, or CSV summaries supplied through local adapter inputs.
- Saved local run history for comparison across workspace types.

## Run

```powershell
pip install -r requirements.txt
python projects/multi-agent-ai-assistant/app.py
```

Set `OPENAI_API_KEY` to swap in provider-backed responses. The default experience is local-first and deterministic.

## Results

- Produces a structured execution brief with assumptions, dependencies, risks, milestones, open questions, critique rounds, and per-agent handoffs.
- Supports concrete workspace types such as project kickoff, roadmap builder, experiment review, PR planning, and model audit.
- Normalizes notes, pasted diffs, and CSV summaries before the role routing starts, then turns those inputs into a visible normalized-input brief with metrics, highlights, and structural signals inside the exported pack.
- Adds explicit next-step ownership guidance so the output reads like a real execution studio rather than a role-play transcript.
- Stores durable local run history with run IDs and timestamps, then surfaces a structured side-by-side run comparison with artifact deltas, section deltas, adapter changes, dependency shifts, and export-pack changes instead of leaving reruns as raw JSON diffs.
- The best default demo path is to load a bundled workspace sample, run it once, inspect the brief pack plus dependency map, then rerun to unlock the structural comparison view.
- Writes each run to a saved on-disk export pack with Markdown, JSON, adapter evidence, ownership, next actions, and a packaged zip archive, while still exposing direct Markdown and JSON downloads in the browser.

## Limitations

- Local mode does not execute external tools or browse the web.
- Memory is file-backed and intentionally lightweight rather than multi-user.
- Routing is role-based rather than graph-based, so the value is in the brief quality, critique flow, and export pack rather than autonomous tool use.

## Demo Asset

![Multi-Agent AI Assistant demo asset](data/research/demo-card.svg)
