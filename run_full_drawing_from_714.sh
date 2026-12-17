#!/usr/bin/env bash
# 整图 7.14 起计算流水线：假定 5.29 几何步骤已完成。
# 前置：{图号}_output/529-stage4/{图号}_structure_graph.pkl
# 导出 JSON 须事先完成，例如：
#   python batch_export_test_input.py --src 2026.1-1 --cfg test_input/2016_config.json --with-legend
# 局部图批处理见 run_stats.sh。
#
# 用法：
#   ./run_full_drawing_from_714.sh --src 2026.1-1
#   ./run_full_drawing_from_714.sh --src 2026.1-2/2026.1-2
#   ./run_full_drawing_from_714.sh --src 2026.1-2/2026.1-2 --output-root /path/to/out
#
# --src：相对代码根目录的 DXF 路径（可带或不带 .dxf）；亦兼容 test_input/{图号}.dxf。
# 传给 Python 的仅为 --stem=图名（basename）。产物默认：{图号}_output/

set -euo pipefail

CODE_ROOT="$(cd "$(dirname "$0")" && pwd)"
TEST_INPUT="${CODE_ROOT}/test_input"
SRC=""
OUTPUT_ROOT=""

usage() {
  echo "Usage: ./run_full_drawing_from_714.sh --src <path> [--output-root DIR]"
  echo "Example: ./run_full_drawing_from_714.sh --src 2026.1-1"
  echo "Example: ./run_full_drawing_from_714.sh --src 2026.1-2/2026.1-2"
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

DXF=""
if [[ -f "${CODE_ROOT}/${REL}.dxf" ]]; then
  DXF="${CODE_ROOT}/${REL}.dxf"
elif [[ -f "${CODE_ROOT}/${REL}.DXF" ]]; then
  DXF="${CODE_ROOT}/${REL}.DXF"
elif [[ -f "${TEST_INPUT}/${REL}.dxf" ]]; then
  DXF="${TEST_INPUT}/${REL}.dxf"
elif [[ -f "${TEST_INPUT}/${REL}.DXF" ]]; then
  DXF="${TEST_INPUT}/${REL}.DXF"
fi
if [[ -z "$DXF" ]]; then
  echo "Missing DXF: ${CODE_ROOT}/${REL}.dxf"
  echo "Also tried: ${TEST_INPUT}/${REL}.dxf"
  exit 1
fi

STEM="$(basename "$DXF")"
STEM="${STEM%.*}"

if [[ -z "$OUTPUT_ROOT" ]]; then
  OUT="${CODE_ROOT}/${STEM}_output"
else
  OUT="${OUTPUT_ROOT}/${STEM}_output"
fi

LEGEND_JSON="${TEST_INPUT}/${STEM}-图例.json"
GEO_JSON="${TEST_INPUT}/${STEM}-巷道.json"
TEXT_JSON="${TEST_INPUT}/${STEM}-文字.json"
FACILITY_JSON="${TEST_INPUT}/${STEM}-设施.json"

if [[ ! -f "$GEO_JSON" ]]; then
  echo "Missing ${GEO_JSON}"
  echo "Export first: python batch_export_test_input.py --src ${REL} --cfg <export-config.json> --with-legend"
  exit 1
fi
if [[ ! -f "$LEGEND_JSON" ]]; then
  echo "Missing legend JSON: ${LEGEND_JSON}"
  echo "Export first: python batch_export_test_input.py --src ${REL} --cfg <export-config.json> --with-legend"
  exit 1
fi

S529_4="${OUT}/529-stage4"
S714_1="${OUT}/714-stage1"
S714_2="${OUT}/714-stage2"
STRUCTURE_PKL="${S529_4}/${STEM}_structure_graph.pkl"
TEXTS_PKL="${S714_1}/${STEM}-structure_graph_with_texts.pkl"
EXPORT_CFG="${CODE_ROOT}/${STEM}/config.json"
if [[ ! -f "$EXPORT_CFG" ]]; then
  EXPORT_CFG="${CODE_ROOT}/$(dirname "$REL")/config.json"
fi
if [[ ! -f "$EXPORT_CFG" ]]; then
  echo "Missing export config for stage2: ${EXPORT_CFG}"
  echo "Place config.json beside the drawing folder, e.g. ${CODE_ROOT}/${STEM}/config.json"
  exit 1
fi
if [[ ! -f "$STRUCTURE_PKL" ]]; then
  echo "Missing 5.29 structure graph: ${STRUCTURE_PKL}"
  echo "Run first: ./run_full_drawing.sh --src ${REL}"
  echo "Or complete the 5.29 pipeline for this drawing."
  exit 1
fi

echo
echo "========== FULL DRAWING ${STEM} (${REL}) 7.14+ -> ${OUT} =========="
echo "Using export config: ${EXPORT_CFG}"
echo "Using structure pkl: ${STRUCTURE_PKL}"

mkdir -p "$S714_1" "$S714_2"

echo "[1/1] 7.14 annotation + facility (含整图专用：标注图例模板与识别规则)"
cd "${CODE_ROOT}/7.14"

python step1a/0_retrieved_elements_graph.py --stem="$STEM" --text-json "$TEXT_JSON" --corridor-json "$GEO_JSON" --output-dir "$S714_1" --no-png
python step1a/1_extract_retrieval_templates.py --stem="$STEM" --legend-json "$LEGEND_JSON" --output-dir "$S714_1"
python step1a/2_retrieval_rules.py --stem="$STEM" --output-dir "$S714_1"
python step1a/3_apply_retrieval_rules.py --stem="$STEM" --corridor-json "$GEO_JSON" --output-dir "$S714_1" --no-png
python step1a/4_final_clusters.py --stem="$STEM" --corridor-json "$GEO_JSON" --output-dir "$S714_1" --no-png

python step1b/0_structure_graph_with_texts.py --stem="$STEM" --structure-pkl "$STRUCTURE_PKL" --step1a-output-dir "$S714_1" --output-dir "$S714_1"

python stage2/0_facility_primitives_graph.py --stem="$STEM" --export-cfg "$EXPORT_CFG" --facility-json "$FACILITY_JSON" --output-dir "$S714_2"
python stage2/2_build_facility_graph.py --stem="$STEM" --output-dir "$S714_2"
python stage2/3_structure_graph_with_facilities.py --stem="$STEM" --structure-pkl "$TEXTS_PKL" --output-dir "$S714_2" --corridor-json "$GEO_JSON" --no-png

cd "${CODE_ROOT}"
python collect_pipeline_stats.py --stem="$STEM" --output-root "$OUT"

echo
echo "Full drawing (7.14+) finished: ${STEM}"
echo "Rules:     ${S714_1}/${STEM}-retrieval_rules.json"
echo "Next: ./run_stats.sh --src ${REL}"
