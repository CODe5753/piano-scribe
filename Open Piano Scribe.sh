#!/bin/sh
cd "$(dirname "$0")" || exit 1
# Desktop launchers may start without the user's interactive shell profile.
PATH="${PATH}:$HOME/.local/bin:$HOME/.deno/bin:/opt/homebrew/bin:/usr/local/bin"
export PATH

if command -v uv >/dev/null 2>&1; then
    printf '%s\n' 'Opening Piano Scribe in your browser. The first launch may take a few minutes.'
    uv run --frozen piano-scribe-gui "$@" && exit 0
    result=$?
else
    printf '%s\n' 'Piano Scribe needs uv to start. See Installation in README.md.' >&2
    if [ "$(uname -s)" = Darwin ]; then
        printf '%s\n' 'With Homebrew installed, run: brew install git uv ffmpeg deno cairo' >&2
    else
        printf '%s\n' 'On Debian or Ubuntu, follow the README steps for Git, uv, FFmpeg, build tools, fonts and Deno.' >&2
    fi
    result=1
fi
if [ -t 0 ]; then
    printf '%s' 'Press Enter to close. '
    read -r answer
fi
exit "$result"
