#!/usr/bin/env sh
set -eu

root_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
source_file="$root_dir/spec/MCF.md"
tex_file="$root_dir/spec/MCF.tex"
pdf_file="$root_dir/spec/MCF.pdf"
template_file="$root_dir/spec/template.tex"
toolchain_file="$root_dir/tools/spec-toolchain.env"
SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1785024000}
export SOURCE_DATE_EPOCH

if [ ! -f "$toolchain_file" ]; then
  echo "Missing pinned toolchain declaration: $toolchain_file" >&2
  exit 1
fi
# shellcheck source=../tools/spec-toolchain.env
. "$toolchain_file"

pandoc_command=${PANDOC:-pandoc}
tectonic_command=${TECTONIC:-tectonic}

if ! command -v "$pandoc_command" >/dev/null 2>&1; then
  echo "pandoc is required to build the TeX and PDF editions." >&2
  exit 1
fi
if ! command -v "$tectonic_command" >/dev/null 2>&1; then
  echo "Tectonic $TECTONIC_VERSION is required to build the PDF edition." >&2
  exit 1
fi

actual_pandoc=$("$pandoc_command" --version | sed -n '1s/^pandoc //p')
actual_tectonic=$("$tectonic_command" --version | sed -n 's/^Tectonic //p')
if [ "$actual_pandoc" != "$PANDOC_VERSION" ]; then
  echo "Expected Pandoc $PANDOC_VERSION, found ${actual_pandoc:-unknown}." >&2
  exit 1
fi
if [ "$actual_tectonic" != "$TECTONIC_VERSION" ]; then
  echo "Expected Tectonic $TECTONIC_VERSION, found ${actual_tectonic:-unknown}." >&2
  exit 1
fi

sed '1d' "$source_file" | "$pandoc_command" - \
  --from=gfm+tex_math_dollars \
  --to=latex \
  --standalone \
  --shift-heading-level-by=-1 \
  --template="$template_file" \
  --toc \
  --output="$tex_file"

sed '1d' "$source_file" | "$pandoc_command" - \
  --from=gfm+tex_math_dollars \
  --shift-heading-level-by=-1 \
  --template="$template_file" \
  --toc \
  --pdf-engine="$tectonic_command" \
  --pdf-engine-opt="-b" \
  --pdf-engine-opt="$TECTONIC_BUNDLE" \
  --output="$pdf_file"

echo "Generated spec/MCF.tex and spec/MCF.pdf"
