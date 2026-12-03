#!/usr/bin/env bash
# Unified LLM CLI launcher for scripts/*/run_agent.sh.
# Supports AGENT_CLI=claude (default, Claude Code) and AGENT_CLI=copilot (GitHub Copilot CLI).
set -uo pipefail

PROMPT=""
MODEL_ARG=""
MAX_TURNS="400"
OUTPUT_FORMAT="json"
TOOLS=""
ALLOWED_TOOLS=""

while [ $# -gt 0 ]; do
  case "$1" in
    -p|--prompt)
      PROMPT="${2:-}"; shift 2 ;;
    --model)
      MODEL_ARG="${2:-}"; shift 2 ;;
    --max-turns)
      MAX_TURNS="${2:-}"; shift 2 ;;
    --output-format)
      OUTPUT_FORMAT="${2:-}"; shift 2 ;;
    --tools)
      TOOLS="${2:-}"; shift 2 ;;
    --allowedTools|--allowed-tools)
      ALLOWED_TOOLS="${2:-}"; shift 2 ;;
    *)
      echo "run_llm.sh: unknown argument: $1" >&2
      exit 2 ;;
  esac
done

CLI="${AGENT_CLI:-claude}"

case "$CLI" in
  claude)
    ARGS=(-p "$PROMPT" --model "${MODEL_ARG:-sonnet}" --max-turns "$MAX_TURNS" --output-format "$OUTPUT_FORMAT")
    [ -n "$TOOLS" ] && ARGS+=(--tools "$TOOLS")
    [ -n "$ALLOWED_TOOLS" ] && ARGS+=(--allowedTools "$ALLOWED_TOOLS")
    exec claude "${ARGS[@]}"
    ;;
  copilot)
    if [ "${GITHUB_ACTIONS:-false}" = "true" ] && [ -z "${COPILOT_GITHUB_TOKEN:-}" ] && [ -z "${GITHUB_TOKEN:-}" ]; then
      echo "AGENT_CLI=copilot requires COPILOT_GITHUB_TOKEN (or GITHUB_TOKEN with copilot-requests: write) on GitHub Actions" >&2
      exit 1
    fi

    # Map Claude Code shorthand aliases to Copilot CLI model IDs; pass explicit names through unchanged.
    case "${MODEL_ARG:-auto}" in
      ""|default) COPILOT_MODEL="auto" ;;
      sonnet)     COPILOT_MODEL="claude-sonnet-4.5" ;;
      haiku)      COPILOT_MODEL="claude-haiku-4.5" ;;
      opus)       COPILOT_MODEL="claude-opus-4.5" ;;
      *)          COPILOT_MODEL="$MODEL_ARG" ;;
    esac

    ARGS=(
      -p "$PROMPT"
      --model "$COPILOT_MODEL"
      --output-format json
      --stream off
      --allow-all-tools
      --disable-builtin-mcps
      --no-ask-user
      --no-auto-update
      --no-custom-instructions
      --available-tools bash view create edit
      --secret-env-vars=COPILOT_GITHUB_TOKEN,GITHUB_TOKEN,ARTIFACT_PASSPHRASE,SOURCE_REPO_TOKEN,LLM_API_KEY,ANTHROPIC_API_KEY,CLAUDE_CODE_OAUTH_TOKEN
    )
    if [ -n "${COPILOT_MAX_AI_CREDITS:-}" ]; then
      ARGS+=(--max-ai-credits "$COPILOT_MAX_AI_CREDITS")
    fi
    exec copilot "${ARGS[@]}"
    ;;
  *)
    echo "Unsupported AGENT_CLI='$CLI' (expected 'claude' or 'copilot')" >&2
    exit 1
    ;;
esac
