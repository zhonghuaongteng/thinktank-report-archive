#!/usr/bin/env bash
# 用法：scripts/weekly/gen_explainer.sh <输出文件> <图解说明文件>
# 图解说明文件写两段：“画面：……”和“标注：”（每行一条，原样画进图里）。
# 调用 Gemini（agy）按 config/explainer_style.txt 的统一画风出一张图；按会话编号取图，可并行。
out="$1"; B=/c/Users/WINDOWS/.gemini/antigravity-cli/brain
for try in 1 2 3; do
  json=$(timeout 500 agy --model gemini-4-carbon-high -p "$(cat "$(dirname "$0")/../../config/explainer_style.txt")

$(cat "$2")" --mode accept-edits --output-format json 2>/dev/null)
  cid=$(printf '%s' "$json" | grep -oE '"conversation_id":"[^"]+"' | head -1 | cut -d'"' -f4)
  [ -n "$cid" ] || continue
  f=$(find "$B/$cid" \( -name "*.jpg" -o -name "*.png" -o -name "*.webp" \) -printf "%T@ %p\n" 2>/dev/null | sort -n | tail -1 | cut -d' ' -f2-)
  if [ -n "$f" ]; then cp "$f" "$out"; echo "ok $out ($cid)"; exit 0; fi
done
echo "fail $out"; exit 1
