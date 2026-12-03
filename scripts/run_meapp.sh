#!/usr/bin/env bash
# One-click launcher to run MEAPP (Etubel Printer) Android tests on GitHub Actions
# using GitHub Copilot CLI + Microsoft MAI Code 2 (1 Premium Request per phone).
#
# Usage:
#   bash scripts/run_meapp.sh
#   bash scripts/run_meapp.sh --personas meapp_tw_std,meapp_cn_std
#   bash scripts/run_meapp.sh --model auto
set -euo pipefail

REPO="${TESTERS_REPO:-c24712003/mobile-agent-testers}"
MODEL="${MODEL:-mai-code-2}"
PERSONAS="${ANDROID_PERSONAS:-meapp_tw_std,meapp_tw_large,meapp_tw_dark,meapp_cn_std,meapp_cn_large,meapp_tw_tablet}"
REF="${MEAPP_REF:-}"

while [ $# -gt 0 ]; do
  case "$1" in
    --model)    MODEL="${2:-}"; shift 2 ;;
    --personas) PERSONAS="${2:-}"; shift 2 ;;
    --ref)      REF="${2:-}"; shift 2 ;;
    --repo)     REPO="${2:-}"; shift 2 ;;
    -h|--help)
      echo "Usage: bash scripts/run_meapp.sh [--model mai-code-2|auto] [--personas id1,id2] [--ref branch]"
      exit 0 ;;
    *)
      echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

ANDROID_BUILD="PUPPETEER_SKIP_DOWNLOAD=1 npm install --no-audit --no-fund && npm run build:with-mobile && npx cap sync android && sed -i 's/minSdkVersion = 23/minSdkVersion = 24/' android/variables.gradle && sed -i \"s/abiFilters 'arm64-v8a', 'armeabi-v7a'/abiFilters 'arm64-v8a', 'armeabi-v7a', 'x86_64'/\" android/app/build.gradle && (cd android && chmod +x gradlew && ./gradlew assembleDebug)"

ARGS=(
  workflow run agent-testers.yml
  -R "$REPO"
  -f "model=$MODEL"
  -f "source_repo=Etubel/MEAPP"
  -f "app_dir=."
  -f "app_id=com.etubel.me"
  -f "brief=briefs/meapp.md"
  -f "android_build=$ANDROID_BUILD"
  -f "apk_path=android/app/build/outputs/apk/debug/app-debug.apk"
  -f "android_personas=$PERSONAS"
  -f "ios_personas=none"
)
[ -n "$REF" ] && ARGS+=(-f "ref=$REF")

echo "Triggering MEAPP test run on $REPO"
echo "  Model:    $MODEL"
echo "  Personas: $PERSONAS"
gh "${ARGS[@]}"
