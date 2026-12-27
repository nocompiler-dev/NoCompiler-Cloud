#!/usr/bin/env bash
# Compile against the worker revision without modifying the upstream checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
source_repo=${1:-../NoCompiler}
revision=${NOCOMPILER_REV:-d43694026981f5da540c4495e993af018c3e44ad}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git -C "$source_repo" archive "$revision" | tar -x -C "$tmp"
main="$tmp/crates/nocompiler-cli/src/main.rs"
sed -i 's/^fn main() -> ExitCode {/#[allow(dead_code)] fn original_main() -> ExitCode {/' "$main"
cat tools/cloud_options.rs >> "$main"
cargo run --quiet --locked --manifest-path "$tmp/Cargo.toml" -p nocompiler-cli \
  --bin nocompiler > "$tmp/options.json"
cp "$tmp/options.json" "${2:-nocompiler_cloud/options.json}"
