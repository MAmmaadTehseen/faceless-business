#!/usr/bin/env bash
# Sprint 3 sample rendering with the correct per-step LunaRoute models (local .env carries a
# CLAUDE_MODEL override the gateway cannot serve; the LLM_MODEL_* env overrides win over it).
# Usage: .venv/bin/python scripts/render_sprint3_samples.py --only <channel> via this wrapper.
set -euo pipefail
cd "$(dirname "$0")/.."
export LLM_MODEL_QA=glm-5.3-vision
export LLM_MODEL_VISION=glm-5.3-vision
export LLM_MODEL_FOOTAGE_PLAN=glm-5.3
export LLM_MODEL_FOOTAGE_MATCH=glm-5.3-vision
export LLM_MODEL_FOOTAGE_VERIFY=glm-5.3-vision
export LLM_MODEL_HOOK_CANDIDATES=glm-5.3
export LLM_MODEL_HOOK_JUDGE=glm-5.3-flash
export LLM_MODEL_HOOK_REWRITE=glm-5.3
export LLM_MODEL_THUMB_PLAN=glm-5.3
export LLM_MODEL_THUMB_JUDGE=glm-5.3-vision
exec .venv/bin/python scripts/render_sprint3_samples.py "$@"
