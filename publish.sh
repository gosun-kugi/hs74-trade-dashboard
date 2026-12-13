#!/usr/bin/env bash
# HS74ダッシュボード（GitHub Pages）へ最新データを反映してpushする
set -euo pipefail
cd "$HOME/workspace/hs74_pages"
python3 build_data.py >/dev/null
if git diff --quiet && git diff --cached --quiet; then
  echo "GitHub Pages: no changes"
  exit 0
fi
git add -A
git -c user.name='Muse' -c user.email='noreply@muse.dev' commit -q -m "データ更新 $(date +%Y-%m-%d)"
git push -q origin main
echo "GitHub Pages published: https://gosun-kugi.github.io/hs74-trade-dashboard/"
