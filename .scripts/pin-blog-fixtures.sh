#!/usr/bin/env bash
set -euo pipefail

SOURCE_REPOSITORY="${BLOG_SOURCE_REPOSITORY:-https://github.com/relux-works/blog}"
COMMIT="${1:-}"
OUTPUT_DIR="${2:-fixtures/blog}"

if [[ -z "$COMMIT" ]]; then
  echo "usage: $0 <commit-hash> [output-dir]" >&2
  exit 64
fi

unsafe_output_directory() {
  echo "UNSAFE_OUTPUT_DIR: refusing unsafe output directory: $OUTPUT_DIR" >&2
  exit 64
}

validate_output_directory() {
  local component
  local candidate=""
  local -a components=()

  if [[ -z "$OUTPUT_DIR" || "${OUTPUT_DIR//\//}" == "" ]]; then
    unsafe_output_directory
  fi

  if [[ "$OUTPUT_DIR" == /* ]]; then
    candidate="/"
  fi
  IFS='/' read -r -a components <<< "$OUTPUT_DIR"
  for component in "${components[@]}"; do
    [[ -z "$component" ]] && continue
    if [[ "$component" == "." || "$component" == ".." ]]; then
      unsafe_output_directory
    fi

    if [[ "$candidate" == "/" ]]; then
      candidate="/$component"
    elif [[ -z "$candidate" ]]; then
      candidate="$component"
    else
      candidate="$candidate/$component"
    fi

    if [[ -L "$candidate" ]]; then
      unsafe_output_directory
    fi
    if [[ -e "$candidate" && ! -d "$candidate" ]]; then
      unsafe_output_directory
    fi
  done

  if [[ -L "$OUTPUT_DIR" || ( -e "$OUTPUT_DIR" && ! -d "$OUTPUT_DIR" ) ]]; then
    unsafe_output_directory
  fi
}

validate_output_directory

REPOSITORY_DIR="$(mktemp -d "${TMPDIR:-/tmp}/pin-blog-fixtures.XXXXXX")"
cleanup() {
  rm -rf "$REPOSITORY_DIR"
}
trap cleanup EXIT

git clone --quiet --filter=blob:none --no-checkout "$SOURCE_REPOSITORY" "$REPOSITORY_DIR"
git -C "$REPOSITORY_DIR" fetch --quiet origin "$COMMIT"
git -C "$REPOSITORY_DIR" checkout --quiet --detach "$COMMIT"

RESOLVED_COMMIT="$(git -C "$REPOSITORY_DIR" rev-parse HEAD)"
if [[ "$RESOLVED_COMMIT" != "$COMMIT" ]]; then
  echo "commit did not resolve exactly: requested $COMMIT, got $RESOLVED_COMMIT" >&2
  exit 1
fi

PINNED_DATE="$(git -C "$REPOSITORY_DIR" show -s --format=%cI HEAD | cut -dT -f1)"
rm -rf -- "$OUTPUT_DIR"
mkdir -p -- "$OUTPUT_DIR"

python3 - "$REPOSITORY_DIR" "$OUTPUT_DIR" "$SOURCE_REPOSITORY" "$RESOLVED_COMMIT" "$PINNED_DATE" <<'PY'
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

repository = Path(sys.argv[1])
output = Path(sys.argv[2])
source_repository = sys.argv[3]
commit = sys.argv[4]
pinned_date = sys.argv[5]
name_pattern = re.compile(r"^(?P<slug>.+)\.(?P<language>[a-z]{2,3})\.(?P<extension>md|mdx)$")

entries = []
for source in sorted((repository / "posts").iterdir()):
    if not source.is_file():
        continue
    match = name_pattern.fullmatch(source.name)
    if match is None:
        continue
    language = match.group("language")
    destination = output / language / f"{match.group('slug')}.{match.group('extension')}"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    data = destination.read_bytes()
    entries.append(
        {
            "path": destination.relative_to(output).as_posix(),
            "language": language,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size_bytes": len(data),
            "source_path": source.relative_to(repository).as_posix(),
        }
    )

if not entries:
    raise SystemExit("no Markdown or MDX posts found under posts/")

manifest = {
    "schema_version": 1,
    "source_repository": source_repository,
    "pinned_commit": commit,
    "pinned_date": pinned_date,
    "files": entries,
}
(output / "manifest.json").write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)
(output / "README.md").write_text(
    f"""# Pinned Relux Works blog fixtures

This directory is an offline, byte-for-byte snapshot of the Markdown post
sources from <{source_repository}> at commit `{commit}`, dated {pinned_date}.
Files are grouped by their original language; translations are retained as
separate originals rather than merged or rewritten.

The upstream repository states: \"© 2026 RELUX WORKS LLC. Content may be quoted
with attribution and a link.\" That upstream content notice applies to these
fixtures. The surrounding `semantic-cores` repository remains licensed under
the Apache License, Version 2.0.

Reproduce the snapshot from the pinned commit:

```bash
.scripts/pin-blog-fixtures.sh {commit}
python3 tools/verify_fixtures.py fixtures/blog
```
""",
    encoding="utf-8",
)
PY

echo "Pinned $SOURCE_REPOSITORY@$RESOLVED_COMMIT into $OUTPUT_DIR"
