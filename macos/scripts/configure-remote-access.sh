#!/bin/bash
set -Eeuo pipefail

if [ "$(uname -s)" != Darwin ]; then
    echo 'This script requires macOS.' >&2
    exit 1
fi

systemsetup='/usr/sbin/systemsetup'
if [ ! -x "$systemsetup" ]; then
    echo "Missing macOS systemsetup: $systemsetup" >&2
    exit 1
fi

echo 'Current Remote Login state:'
"$systemsetup" -getremotelogin

if "$systemsetup" -getremotelogin 2>/dev/null | grep -qi 'on'; then
    echo 'Remote Login is already enabled.'
else
    echo 'Enabling Remote Login. macOS may ask for an administrator password.'
    sudo "$systemsetup" -setremotelogin on
    "$systemsetup" -getremotelogin
fi

echo
echo 'SSH is now available. Use the Mac username and its Tailscale address from'
echo 'another device, for example: ssh <mac-username>@100.x.x.x'

tailscale=''
for candidate in \
    "$(command -v tailscale 2>/dev/null || true)" \
    /Applications/Tailscale.app/Contents/MacOS/Tailscale \
    /Applications/Tailscale.app/Contents/MacOS/TailscaleCLI; do
    if [ -n "$candidate" ] && [ -x "$candidate" ]; then
        tailscale="$candidate"
        break
    fi
done

if [ -n "$tailscale" ]; then
    echo
    echo 'Tailscale addresses:'
    "$tailscale" ip -4 || echo 'Tailscale is installed but not connected yet.' >&2
else
    echo
    echo 'Tailscale CLI was not found. Open Tailscale and copy the Mac address'
    echo 'from the Machines list.'
fi
