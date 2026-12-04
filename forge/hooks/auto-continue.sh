#!/usr/bin/env bash
script="$(dirname -- "$0")/auto-continue.py"
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    if command -v py >/dev/null 2>&1; then exec py -3 "$script"; fi
    if command -v python >/dev/null 2>&1; then exec python "$script"; fi
    ;;
esac
if command -v python3 >/dev/null 2>&1; then exec python3 "$script"; fi
if command -v python >/dev/null 2>&1; then exec python "$script"; fi
# No Python: leave the manual workflow available.
exit 0
