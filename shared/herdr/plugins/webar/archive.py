"""Read the bounded Exchange audit count without blocking the mailbox pane."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from panel import FetchError, configured_account, day_bounds

REFRESH_SECONDS = 300
TIMEOUT_SECONDS = 50
AUDIT_SCRIPT = Path(__file__).with_name("archive_audit.ps1")


class ArchiveCounter:
    def __init__(self):
        self.config = None
        self.day = None
        self.count = None
        self.process = None
        self.started = 0
        self.next_refresh = 0

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.kill()
            self.process.communicate()
            self.process = None

    def label(self, settings, now):
        since = settings.get("inbox_archive_since_utc")
        if not since:
            self.close()
            self.config = None
            return ""
        config = (since, settings.get("inbox_archive_powershell"), settings.get("inbox_archive_modules"))
        if self.config != config or self.day != now.date():
            self.close()
            self.config, self.day = config, now.date()
            self.count, self.next_refresh = None, 0
        clock = time.monotonic()
        if self.process is not None:
            if self.process.poll() is not None:
                output, _ = self.process.communicate()
                try:
                    value = json.loads(output)["count"]
                    self.count = value if not self.process.returncode and type(value) is int and value >= 0 else None
                except (ValueError, KeyError, TypeError):
                    self.count = None
                self.process = None
            elif clock - self.started >= TIMEOUT_SECONDS:
                self.close()
                self.count = None
        if self.process is None and clock >= self.next_refresh:
            self.next_refresh = clock + REFRESH_SECONDS
            self.start(config, now, clock)
        return str(self.count) if self.count is not None else "—"

    def start(self, config, now, clock):
        since, powershell, module_dir = config
        try:
            enabled = datetime.fromisoformat(since.replace("Z", "+00:00"))
            start = max(enabled, day_bounds(now)[0]).astimezone(timezone.utc)
            executable = powershell or shutil.which("pwsh")
            if not executable:
                return
            args = [str(executable), "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
                    str(AUDIT_SCRIPT), "-Account", configured_account(),
                    "-Since", start.isoformat(), "-Until", now.astimezone(timezone.utc).isoformat()]
            env = os.environ.copy()
            if module_dir:
                env["PSModulePath"] = os.pathsep.join(filter(None, (module_dir, env.get("PSModulePath"))))
            self.process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                            stderr=subprocess.DEVNULL, text=True, encoding="utf-8", env=env)
            self.started = clock
        except (OSError, ValueError, TypeError, AttributeError, FetchError):
            self.count = None
