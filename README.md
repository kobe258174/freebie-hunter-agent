# Freebie Hunter Agent (OpenClaw Challenge prototype)

A personal agent that hunts free developer offers (cloud credits, free VPS,
API token grants) and filters them before a human ever sees them.

Built for the DEV OpenClaw Challenge (round 2) by kobe258174.

## How it works

1. **Search** - Keenable web search API (100k free requests/month) runs
   public queries for free offers.
2. **Dedupe** - candidates are merged and deduplicated by URL.
3. **Score** - an LLM (TeleAI Xing model, free tier) scores each offer on
   authenticity, card/KYC risk, deadline and whether it is worth claiming.
4. **Report** - output is a structured daily report. Only verified,
   no-card offers are recommended. Nothing is registered or claimed
   automatically - a human decides.

OpenClaw runs the agent with the free model as its brain through a local
OpenAI-compatible shim (`teleai_shim.py`) that forwards to the provider
without storing any key in files.

## Files

- `freebie_hunter.py` - search, dedupe, score, report pipeline
- `teleai_shim.py` - local OpenAI-compatible forwarding shim for OpenClaw
- `sample-report.md` - a real run output (2026-12-22)

## Status

Prototype. OpenClaw core + free-model brain verified. The pipeline runs
standalone; wiring it as an OpenClaw tool/skill is in progress.
