#!/usr/bin/env bash
set -euo pipefail

COLAB="$HOME/.local/bin/colab2"
SESS="skyguard-l4-figs"
REPO="/mnt/e/Projects/skyguard-evacuation"
OUT="$REPO/evaluation/paper_tits_2026_l4"

echo "[EXEC] Running run_colab_l4_supplementary.py on L4 GPU (--timeout 600)..."
$COLAB exec --timeout 600 -s "$SESS" -f "$OUT/run_colab_l4_supplementary.py"

for out_f in \
  RUN_METADATA.json \
  e3a_spatiotemporal_ctm.json \
  e3b_gpu_permutation_audit.json \
  e3c_l4_perception_surface.json; do
  echo "[DOWNLOAD] $out_f"
  $COLAB download -s "$SESS" "/content/l4_out/$out_f" "$OUT/$out_f"
done

cd "$OUT"
sha256sum RUN_METADATA.json e3a_spatiotemporal_ctm.json e3b_gpu_permutation_audit.json e3c_l4_perception_surface.json run_colab_l4_supplementary.py > SHA256SUMS.txt

echo "[CLEANUP] Stopping Colab L4 session $SESS..."
$COLAB stop -s "$SESS"
echo "[ALL_DONE]"
