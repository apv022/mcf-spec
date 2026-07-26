#!/usr/bin/env sh
set -eu

root_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
source_file="$root_dir/spec/MCF.md"
tex_file="$root_dir/spec/MCF.tex"
pdf_file="$root_dir/spec/MCF.pdf"
template_file="$root_dir/spec/template.tex"
SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1785024000}
export SOURCE_DATE_EPOCH

if ! command -v pandoc >/dev/null 2>&1; then
  echo "pandoc is required to build the TeX and PDF editions." >&2
  exit 1
fi

sed '1d' "$source_file" | pandoc - \
  --from=gfm+tex_math_dollars \
  --to=latex \
  --standalone \
  --shift-heading-level-by=-1 \
  --template="$template_file" \
  --toc \
  --output="$tex_file"

if command -v tectonic >/dev/null 2>&1; then
  pdf_engine=tectonic
elif command -v xelatex >/dev/null 2>&1; then
  pdf_engine=xelatex
elif command -v lualatex >/dev/null 2>&1; then
  pdf_engine=lualatex
elif command -v pdflatex >/dev/null 2>&1; then
  pdf_engine=pdflatex
else
  echo "TeX generated at $tex_file; no TeX PDF engine was found." >&2
  exit 1
fi

sed '1d' "$source_file" | pandoc - \
  --from=gfm+tex_math_dollars \
  --shift-heading-level-by=-1 \
  --template="$template_file" \
  --toc \
  --pdf-engine="$pdf_engine" \
  --output="$pdf_file"

echo "Generated spec/MCF.tex and spec/MCF.pdf"
