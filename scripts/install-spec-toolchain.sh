#!/usr/bin/env sh
set -eu

root_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
# shellcheck source=../tools/spec-toolchain.env
. "$root_dir/tools/spec-toolchain.env"

tool_dir=${MCF_TOOL_DIR:-"$root_dir/.tools"}
mkdir -p "$tool_dir/bin"

python3 -m pip install \
  --disable-pip-version-check \
  --target "$tool_dir/pandoc" \
  "pypandoc_binary==$PYPANDOC_BINARY_VERSION"
ln -sf "$tool_dir/pandoc/pypandoc/files/pandoc" "$tool_dir/bin/pandoc"

archive="$tool_dir/tectonic.tar.gz"
url="https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%40$TECTONIC_VERSION/tectonic-$TECTONIC_VERSION-x86_64-unknown-linux-gnu.tar.gz"
curl --fail --location --silent --show-error "$url" --output "$archive"
printf '%s  %s\n' "$TECTONIC_LINUX_X86_64_SHA256" "$archive" | sha256sum --check -
tar -xzf "$archive" -C "$tool_dir/bin" tectonic
rm "$archive"

echo "Installed Pandoc $PANDOC_VERSION and Tectonic $TECTONIC_VERSION in $tool_dir/bin"
