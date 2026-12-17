#!/usr/bin/env bash
# 局部图 7.14 起批处理：假定每张局部图的 5.29 几何步骤已完成。
# 不抽取图例、不定制识别规则；引用整图已产出的 retrieval_rules。
# 整图须先完成：./run_full_drawing.sh 或 ./run_full_drawing_from_714.sh --src <path>
# 每张局部图须已有：{图号}_output/529-stage4/{图号}_structure_graph.pkl
#
# 用法：
#   ./run_stats_from_714.sh --src 2026.1-1
#   ./run_stats_from_714.sh --src 2026.1-2/2026.1-2
#   ./run_stats_from_714.sh --src 2026.1-1 --output-root /path/to/output_root
#
# --src：整图路径（相对代码根目录）；图号取 basename。传给 Python 仅为 --stem=图名。

set -euo pipefail

CODE_ROOT="$(cd "$(dirname "$0")" && pwd)"
TEST_INPUT="${CODE_ROOT}/test_input"
SRC=""
OUTPUT_ROOT=""

usage() {
  echo "Usage: ./run_stats_from_714.sh --src <path> [--output-root DIR]"
  echo "Prerequisite: ./run_full_drawing.sh --src <path> (or run_full_drawing_from_714.sh)"
  echo "Example: ./run_stats_from_714.sh --src 2026.1-1"
  echo "Example: ./run_stats_from_714.sh --src 2026.1-2/2026.1-2"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --src)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Missing value for --src"
        usage
        exit 1
      fi
      SRC="$2"
      shift 2
      ;;
    --output-root)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Missing value for --output-root"
        usage
        exit 1
      fi
      OUTPUT_ROOT="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1"
      usage
      exit 1
      ;;
  esac
done

if [[ -z "$SRC" ]]; then
  usage
  exit 1
fi

if [[ ! -d "$TEST_INPUT" ]]; then
  echo "Missing folder: ${TEST_INPUT}"
  exit 1
fi

REL="${SRC//\\//}"
REL="${REL%.dxf}"
REL="${REL%.DXF}"
FULL_STEM="$(basename "$REL")"

if [[ -z "$OUTPUT_ROOT" ]]; then
  FULL_OUT="${CODE_ROOT}/${FULL_STEM}_output"
else
  FULL_OUT="${OUTPUT_ROOT}/${FULL_STEM}_output"
fi

RULES_JSON="${FULL_OUT}/714-stage1/${FULL_STEM}-retrieval_rules.json"
EXPORT_CFG="${CODE_ROOT}/${FULL_STEM}/config.json"
if [[ ! -f "$EXPORT_CFG" ]]; then
  EXPORT_CFG="${CODE_ROOT}/$(dirname "$REL")/config.json"
fi

if [[ ! -f "$RULES_JSON" ]]; then
  echo "Missing retrieval rules: ${RULES_JSON}"
  echo "Run first: ./run_full_drawing.sh --src ${SRC}"
  echo "Or: ./run_full_drawing_from_714.sh --src ${SRC}"
  exit 1
fi
if [[ ! -f "$EXPORT_CFG" ]]; then
  echo "Missing export config: ${EXPORT_CFG}"
  exit 1
fi

echo "Using full-drawing rules:     ${RULES_JSON}"
echo "Using export config:          ${EXPORT_CFG}"

run_one() {
  local STEM="$1"
  local OUT="$2"

  local S529_4="${OUT}/529-stage4"
  local S714_1="${OUT}/714-stage1"
  local S714_2="${OUT}/714-stage2"

  local GEO_JSON="${TEST_INPUT}/${STEM}-巷道.json"
  local TEXT_JSON="${TEST_INPUT}/${STEM}-文字.json"
  local FACILITY_JSON="${TEST_INPUT}/${STEM}-设施.json"
  local STRUCTURE_PKL="${S529_4}/${STEM}_structure_graph.pkl"
  local TEXTS_PKL="${S714_1}/${STEM}-structure_graph_with_texts.pkl"

  if [[ ! -f "$GEO_JSON" ]]; then
    echo "Missing ${GEO_JSON} — run: python batch_export_test_input.py --cfg <export-config.json>"
    return 1
  fi
  if [[ ! -f "$STRUCTURE_PKL" ]]; then
    echo "Missing 5.29 structure graph: ${STRUCTURE_PKL}"
    echo "Run first: ./run_stats.sh --src ${SRC} (5.29 only for this drawing)"
    echo "Or complete the 5.29 pipeline for ${STEM}."
    return 1
  fi

  mkdir -p "$S714_1" "$S714_2"

  cd "${CODE_ROOT}/7.14"

  # 局部图：跳过 step1a 脚本1/2；识别规则取自整图
  python step1a/0_retrieved_elements_graph.py --stem="$STEM" --text-json "$TEXT_JSON" --corridor-json "$GEO_JSON" --output-dir "$S714_1"
  python step1a/3_apply_retrieval_rules.py --stem="$STEM" --corridor-json "$GEO_JSON" --output-dir "$S714_1" --rules-json "$RULES_JSON"
  python step1a/4_final_clusters.py --stem="$STEM" --corridor-json "$GEO_JSON" --output-dir "$S714_1"

  python step1b/0_structure_graph_with_texts.py --stem="$STEM" --structure-pkl "$STRUCTURE_PKL" --step1a-output-dir "$S714_1" --output-dir "$S714_1"
  python step1b/1_visualize.py --stem="$STEM" --output-dir "$S714_1"

  python stage2/0_facility_primitives_graph.py --stem="$STEM" --export-cfg "$EXPORT_CFG" --facility-json "$FACILITY_JSON" --output-dir "$S714_2"
  python stage2/2_build_facility_graph.py --stem="$STEM" --output-dir "$S714_2"
  python stage2/3_structure_graph_with_facilities.py --stem="$STEM" --structure-pkl "$TEXTS_PKL" --output-dir "$S714_2" --corridor-json "$GEO_JSON"
  python stage2/4_visualize.py --stem="$STEM" --output-dir "$S714_2" --corridor-json "$GEO_JSON"

  cd "${CODE_ROOT}"
  python collect_pipeline_stats.py --stem="$STEM" --output-root "$OUT"
}

shopt -s nullglob
mapfile -t DXFS < <(printf '%s\n' "${TEST_INPUT}"/*.dxf "${TEST_INPUT}"/*.DXF 2>/dev/null | awk 'NF && !seen[tolower($0)]++')
if [[ ${#DXFS[@]} -eq 0 ]]; then
  echo "No DXF found under ${TEST_INPUT}"
  exit 1
fi

COUNT=0
for DXF in "${DXFS[@]}"; do
  STEM="$(basename "$DXF")"
  STEM="${STEM%.*}"
  if [[ "$STEM" == "$FULL_STEM" ]]; then
    echo "Skip full drawing DXF: ${STEM}"
    continue
  fi
  if [[ -z "$OUTPUT_ROOT" ]]; then
    OUT="${CODE_ROOT}/${STEM}_output"
  else
    OUT="${OUTPUT_ROOT}/${STEM}_output"
  fi
  COUNT=$((COUNT + 1))
  echo
  echo "========== LOCAL pipeline ${STEM} 7.14+ → ${OUT} =========="
  run_one "$STEM" "$OUT"
done

if [[ "$COUNT" -eq 0 ]]; then
  echo "No local DXF found under ${TEST_INPUT} (excluding ${FULL_STEM})"
  exit 1
fi

echo
echo "All local pipelines (7.14+) finished. drawings=${COUNT} src=${FULL_STEM}"
