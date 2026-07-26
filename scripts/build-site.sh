#!/usr/bin/env sh
set -eu

root_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
stage_dir=$(mktemp -d "${TMPDIR:-/tmp}/mcf-site.XXXXXX")
cleanup() {
  rm -rf -- "$stage_dir"
}
trap cleanup EXIT HUP INT TERM

if ! command -v mkdocs >/dev/null 2>&1; then
  echo "mkdocs-material is required; install requirements-site.txt." >&2
  exit 1
fi

cp -R "$root_dir/site-src/." "$stage_dir/"
mkdir -p \
  "$stage_dir/versions/1.0" \
  "$stage_dir/versions/1.1" \
  "$stage_dir/downloads" \
  "$stage_dir/schema-files/1.0" \
  "$stage_dir/schema-files/1.1" \
  "$stage_dir/conformance-files"
cp "$root_dir/spec/MCF.md" "$stage_dir/versions/1.1/specification.md"
cp "$root_dir/versions/1.0/spec/MCF.md" "$stage_dir/versions/1.0/specification.md"
cp "$root_dir/docs/course-authoring.md" "$stage_dir/authoring.md"
cp "$root_dir/docs/ecosystem.md" "$stage_dir/ecosystem.md"
cp "$root_dir/spec/MCF.pdf" "$stage_dir/downloads/MCF-1.1.pdf"
cp "$root_dir/versions/1.0/spec/MCF.pdf" "$stage_dir/downloads/MCF-1.0.pdf"
cp "$root_dir/schemas/1.0/"*.json "$stage_dir/schema-files/1.0/"
cp "$root_dir/schemas/1.1/"*.json "$stage_dir/schema-files/1.1/"
cp "$root_dir/conformance/"*.yaml "$stage_dir/conformance-files/"

MCF_SITE_DOCS_DIR="$stage_dir" \
MCF_SITE_OUTPUT_DIR="$root_dir/site" \
  mkdocs build --config-file "$root_dir/mkdocs.yml" --clean --strict
