#!/bin/zsh
set -eu
cd -- "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null; then
  print -u2 "uv를 찾을 수 없습니다. 설치 방법은 README.md를 확인하세요."
  exit 1
fi
exec uv run --frozen piano-scribe --open "$@"
