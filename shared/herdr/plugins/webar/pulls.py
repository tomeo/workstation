"""Compact, read-only list of open pull requests.

Covers the Vartex-AB and Wesports-Scandinavia-AB GitHub organizations through
the existing gh sign-in and GitHub's search API. Each PR takes one line:
short repository name and PR number (ar#145), short author and as much of the
title as fits. Nothing is written to disk and gh is
never allowed to prompt.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import textwrap
import time

import fit
from badges import StyledRow, badge_cells, badge_strip, capsule, powerline, render_line
from panel import clean, draw

ORGS = ("Vartex-AB", "Wesports-Scandinavia-AB")
REFRESH_SECONDS = 300
# Short names; anything not listed falls back to the repository without its
# wesports- prefix and to the first five characters of the author.
REPO_SHORT = {"wesports-arena": "ar", "wesports-data": "dt", "robo-mike": "rm", "libellus": "lb",
              "vartex-service": "vs", "vartexapi": "va"}
AUTHOR_SHORT = {
    "tomeo": "ti",
    "erikbulowwesports": "eb",
    "akjellman": "ak",
    "viktorsoderberg-dotcom": "vs",
}
REPO_PREFIXES = ("wesports-",)
AUTHOR_CHARS = 5
FIELDS = ('if .incomplete_results or (.total_count > 1000) then error("partial PR search") else '
          '.items[] | {id, repo: (.repository_url | split("/") | last), author: .user.login,'
          ' title, draft, number, created: .created_at} end')
OPEN_BLUE = "28;103;153"
REVIEW_BLUE = "17;70;115"
AUTHOR_GRAY = "88;88;88"


class FetchError(Exception):
    """Fixed, safe UI error without raw API diagnostics."""


def search_pulls(query):
    try:
        response = subprocess.run(
            ["gh", "api", "-X", "GET", "search/issues", "--paginate", "-f", "q=" + query,
             "-f", "per_page=100", "--jq", FIELDS],
            capture_output=True, text=True, encoding="utf-8", timeout=30,
            stdin=subprocess.DEVNULL, env=dict(os.environ, GH_PROMPT_DISABLED="1"))
        if response.returncode:
            raise FetchError("GitHub unavailable")
        pulls = [json.loads(line) for line in response.stdout.splitlines() if line.strip()]
        if not all(isinstance(pull, dict) for pull in pulls):
            raise FetchError("GitHub unavailable")
    except subprocess.TimeoutExpired:
        raise FetchError("Timeout") from None
    except FetchError:
        raise
    except Exception:
        raise FetchError("GitHub unavailable") from None
    return pulls


def fetch_pulls():
    """Open PRs with direct review requests for the signed-in user first."""
    query = "is:pr is:open draft:false " + " ".join("org:" + org for org in ORGS)
    pulls = search_pulls(query)
    review_ids = {p["id"] for p in search_pulls(query + " review-requested:@me")} if pulls else set()
    for pull in pulls:
        pull["needs_review"] = pull.get("id") in review_ids
    return sorted(pulls, key=lambda p: (not p["needs_review"], repo(p.get("repo")).lower(),
                                        str(p.get("created"))))


def author(login):
    login = clean(str(login or "?")).removesuffix("[bot]")
    return AUTHOR_SHORT.get(login.lower(), login[:AUTHOR_CHARS])


def repo(name):
    name = clean(str(name or "?"))
    if name.lower() in REPO_SHORT:
        return REPO_SHORT[name.lower()]
    for prefix in REPO_PREFIXES:
        if name.lower().startswith(prefix) and len(name) > len(prefix):
            return name[len(prefix):]
    return name


# Conventional commit prefixes such as "feat(sites): " or "fix!: " say little in a narrow column.
PREFIX = re.compile(r"^[a-z]+(\([^)]*\))?!?:\s*", re.IGNORECASE)


def title(text):
    text = clean(str(text or ""))
    return PREFIX.sub("", text, count=1) or text or "(no title)"


def fitted(text, width):
    return text if len(text) <= width else text[:max(0, width - 1)].rstrip() + "…"


def take_title(text, width, *, at_word=False):
    """Split a title at the available terminal width."""
    if fit.cells(text) <= width:
        return text, ""
    used = 0
    for index, char in enumerate(text):
        used += fit.cells(char)
        if used > width:
            end = text.rfind(" ", 0, index + 1) if at_word else -1
            if end <= 0:
                end = index
            return text[:end].rstrip(), text[end:].lstrip()
    return text, ""


def joined_rows(spans, subject, width):
    room = width - badge_cells(spans) - 1
    if room >= 8 or fit.cells(subject) <= room:
        first, rest = take_title(subject, room, at_word=True)
        spans.append((" " + first, None))
    else:
        rest = subject
    rows = [StyledRow(spans)]
    if rest:
        continuation, leftover = take_title(rest, width - 2)
        if leftover:
            continuation = take_title(rest, width - 3)[0] + "…"
        rows.append(StyledRow([("  " + continuation, None)]))
    return rows


def summary_row(pulls):
    review_count = sum(bool(pull.get("needs_review")) for pull in pulls)
    return badge_strip([(f"🔀 {len(pulls)}", OPEN_BLUE), (f"👀 {review_count}", REVIEW_BLUE)])


def lines_for(pulls, error, width, titles_only=False, *, show_counts=True, joined=False):
    width = max(10, width - 2)
    lines = []
    if error:
        lines += textwrap.wrap("! " + error + (" · stale" if pulls is not None else ""), width) + [""]
    if pulls is None:
        if not error:
            lines.append("… Loading")
        return lines
    pulls = [pull for pull in pulls if not pull.get("draft")]
    if show_counts:
        lines.append(summary_row(pulls))
    if not pulls:
        lines.append("✓ No open PRs")
    for index, pull in enumerate(pulls):
        if joined and index:
            lines.append("")
        number = pull.get("number")
        tag = repo(pull.get("repo")) + (f"#{number}" if isinstance(number, int) else "")
        initials = author(pull.get("author"))
        repo_color = OPEN_BLUE if pull.get("needs_review") else REVIEW_BLUE
        if joined:
            spans = powerline([(tag, repo_color), (initials, AUTHOR_GRAY)])
        else:
            spans = capsule(tag, repo_color) + [(" ", None)] + capsule(initials, AUTHOR_GRAY)
        header_width = badge_cells(spans)
        if joined and not titles_only:
            if header_width > width:
                spans = [(take_title(f"{tag} {initials}", width - 1)[0] + "…", None)]
            lines.extend(joined_rows(spans, title(pull.get("title")), width))
            continue
        if header_width > width:
            lines.append(fitted(f"{tag} {initials}", width))
            continue
        if not titles_only and width >= header_width + 2:
            spans.append((" " + fitted(title(pull.get("title")), width - header_width - 1), None))
        lines.append(StyledRow(spans))
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Print a single snapshot")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    pulls, error, next_refresh = None, None, 0
    previous_frame = None
    fitter = fit.Fitter("prs")
    if not args.once:
        sys.stdout.write("\033[?1049h\033[?25l")
    try:
        while True:
            if time.monotonic() >= next_refresh:
                try:
                    pulls, error = fetch_pulls(), None
                except FetchError as failure:
                    error = str(failure)
                next_refresh = time.monotonic() + REFRESH_SECONDS
            size = fit.content_size()
            lines = lines_for(pulls, error, size.columns)
            if args.once:
                print("\n".join(lines))
                return 1 if error else 0
            frame = (size, pulls, error)
            if frame != previous_frame:
                draw(lines, render_line)
                previous_frame = frame
            if pulls is not None:
                fitter.update(lines_for(pulls, error, fit.UNWRAPPED, titles_only=True), lines)
            time.sleep(1)
    except KeyboardInterrupt:
        return 0
    finally:
        if not args.once:
            sys.stdout.write("\033[?25h\033[?1049l")
            sys.stdout.flush()


if __name__ == "__main__":
    sys.exit(main())
