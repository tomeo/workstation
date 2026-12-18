#!/bin/bash
# macOS entry point. Preview by default; only --apply changes this machine.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec /bin/bash "$root/macos/setup.sh" "$@"
