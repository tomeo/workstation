"""Read-only counts for configured senders in the work Outlook Inbox."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.parse

import fit
from panel import GRAPH, ColoredLine, FetchError, clean, configured_account, draw, read_json

REFRESH_SECONDS = 60


def inbox_senders():
    directory = os.environ.get("HERDR_PLUGIN_CONFIG_DIR")
    if not directory:
        return {}
    try:
        settings = json.loads((Path(directory) / "settings.json").read_text(encoding="utf-8"))
        senders = settings.get("inbox_senders", {})
        return {clean(name): address.strip().casefold() for name, address in senders.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def fetch_inbox_counts(senders):
    deadline = time.monotonic() + 20
    try:
        credentials = subprocess.run(
            [shutil.which("wsg") or "wsg", "graph", "token", "--scopes", "Mail.ReadWrite"],
            capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL,
        )
        token = credentials.stdout.strip()
        if credentials.returncode or not token:
            raise FetchError("Inbox sign-in required")
        profile = read_json(GRAPH + "/me?$select=mail,userPrincipalName", token, deadline)
        if configured_account() not in {str(profile.get(key) or "").lower()
                                        for key in ("mail", "userPrincipalName")}:
            raise FetchError("Wrong inbox account")
        counts = dict.fromkeys(senders.values(), 0)
        filters = ["from/emailAddress/address eq '" + address.replace("'", "''") + "'"
                   for address in counts]
        query = urllib.parse.urlencode({"$select": "from", "$filter": " or ".join(filters), "$top": 200})
        url = GRAPH + "/me/mailFolders/inbox/messages?" + query
        for _ in range(25):
            page = read_json(url, token, deadline)
            for message in page["value"]:
                address = (message.get("from") or {}).get("emailAddress", {}).get("address", "").casefold()
                if address in counts:
                    counts[address] += 1
            url = page.get("@odata.nextLink")
            if not url:
                return {name: counts[address] for name, address in senders.items()}
        raise FetchError("Inbox count incomplete")
    except FetchError:
        raise
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, AttributeError):
        raise FetchError("Inbox unavailable") from None


def lines_for(counts, error):
    lines = []
    if error:
        lines.append("! Inbox stale" if counts is not None else "! " + error)
    for name, count in (counts or {}).items():
        if count > 0:
            badge = str(count)
            lines.append(ColoredLine(f"{badge} {name}", "0", badge, "1;37;48;5;240"))
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Print a single snapshot")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    counts, error, next_refresh = None, None, 0
    fitter = fit.Fitter("email")
    if not args.once:
        sys.stdout.write("\033[?1049h\033[?25l")
    try:
        while True:
            if time.monotonic() >= next_refresh:
                senders = inbox_senders()
                try:
                    counts, error = fetch_inbox_counts(senders) if senders else {}, None
                except FetchError as failure:
                    error = str(failure)
                next_refresh = time.monotonic() + REFRESH_SECONDS
            lines = lines_for(counts, error)
            if args.once:
                print("\n".join(lines))
                return 1 if error else 0
            draw(lines)
            # Leave room for the shared renderer's bottom margin.
            fitter.update(lines, lines, minimum_top_rows=len(lines) + 1)
            time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        if not args.once:
            sys.stdout.write("\033[?25h\033[?1049l")
            sys.stdout.flush()


if __name__ == "__main__":
    sys.exit(main())
