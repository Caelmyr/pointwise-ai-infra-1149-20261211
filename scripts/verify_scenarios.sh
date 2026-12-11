#!/bin/sh
# FilterFolio 复跑命令：边界回归 + 合批归约/策略对照/颜色签出/遮片续印端到端。
# 仅使用 Python 3.11 标准库与仓库内 CLI；每个场景使用全新的 work/verify 目录。
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
ROOM="$ROOT/work/verify"
REP="$ROOM/reports"
rm -rf "$ROOM"
mkdir -p "$REP"

echo '== [1/4] unit regression suite (tests/test_*.py) =='
PYTHONPATH="$ROOT/src" PYTHONDONTWRITEBYTECODE=1 \
  python3 -B -m unittest discover -s tests -p 'test_*.py'

run() {
  name=$1
  room=$2
  shift 2
  ./run --room "$room" "$@" > "$REP/$name.json"
  echo "  captured $name"
}

echo '== [2/4] workflow scenarios through the same CLI entrypoint =='
run route-contrast   "$ROOM/shop" witness-contrast
run route-shift       "$ROOM/shop" shift-compare
run route-duty        "$ROOM/shop" shift-duty
run route-guard       "$ROOM/shop" exact-guard
run route-continuation "$ROOM/shop" continuation
run route-check       "$ROOM/shop" scenario-check

echo '== [3/4] raw CLI chain A: [4,3,3,2], charge 3, shutter narrow + process restart =='
M="$ROOM/cli-meter-4332"
P="$ROOM/cli-press-4332"
run c-register       "$M" register examples/exhibit.json
run c-ingest         "$M" ingest lantern examples/witness-4332.json
run c-analysis       "$M" analysis lantern
run c-issue          "$M" issue lantern 3
run c-export         "$M" export lantern "$ROOM/permit-4332.json"
run c-install        "$P" install "$ROOM/permit-4332.json"
run c-mount          "$P" mount lantern
run c-scan-a         "$P" scan lantern glass-a 1
run c-scan-ab        "$P" scan lantern glass-ab 3
run c-first          "$P" print examples/continue-a-first.json
run c-shutter        "$P" shutter examples/shutter-a-only.json
# 每次 ./run 都是新进程；下一条 print 即“结束进程再开站”后的续印。
run c-second         "$P" print examples/continue-ab-a.json
run c-first-replay   "$P" print examples/continue-a-first.json
run c-shutter-replay "$P" shutter examples/shutter-a-only.json
run c-second-replay  "$P" print examples/continue-ab-a.json
run c-receipt-first  "$P" receipt lantern a-first
run c-panel-a        "$P" panel lantern glass-a
run c-panel-ab       "$P" panel lantern glass-ab
run c-rack           "$P" rack lantern
run c-tally          "$P" tally lantern
run c-usage          "$P" usage-check lantern

echo '== [4/4] raw CLI chain B: [4,2,2,1], exact-color sign-out guard =='
G="$ROOM/cli-meter-4221"
GP="$ROOM/cli-press-4221"
run g-register     "$G" register examples/exhibit.json
run g-ingest       "$G" ingest lantern examples/witness-first.json
run g-analysis     "$G" analysis lantern
run g-issue        "$G" issue lantern 4
run g-export       "$G" export lantern "$ROOM/permit-4221.json"
run g-install      "$GP" install "$ROOM/permit-4221.json"
run g-mount        "$GP" mount lantern
run g-scan-ab      "$GP" scan lantern glass-ab 3
run g-scan-a       "$GP" scan lantern glass-a 1
run g-bad          "$GP" print examples/guard-ab-a.json
run g-bad-replay   "$GP" print examples/guard-ab-a.json
run g-panel-ab     "$GP" panel lantern glass-ab
run g-good         "$GP" print examples/guard-real-a.json
run g-good-replay  "$GP" print examples/guard-real-a.json
run g-panel-a      "$GP" panel lantern glass-a
run g-reuse        "$GP" print examples/guard-reuse-a.json
run g-rack         "$GP" rack lantern
run g-usage        "$GP" usage-check lantern

echo '== asserting captured receipts and ledgers =='
python3 -I scripts/check_verify_reports.py "$REP"

echo
echo "ALL VERIFICATION PASSED"
echo "Reports and rooms: $ROOM"
echo "Key reports:"
echo "  $REP/route-check.json"
echo "  $REP/route-shift.json"
echo "  $REP/c-second.json"
echo "  $REP/g-bad.json"
