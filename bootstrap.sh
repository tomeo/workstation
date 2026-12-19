#!/bin/bash
# macOS entry point. Runs installation immediately.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec /bin/bash "$root/macos/setup.sh" "$@"
