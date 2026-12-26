"""Waybar module: Claude (Pro/Max) usage limits.

Reads the Claude Code OAuth token from ~/.claude/.credentials.json and asks
Anthropic's (undocumented) usage endpoint for the 5-hour and weekly windows.
The result is cached so Waybar can poll often without hammering the API.
Only the standard library is used. The token is never printed or logged.
"""

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

CREDS = Path.home() / ".claude" / ".credentials.json"
CACHE = (
    Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "claude-usage.json"
)
CACHE_TTL = 180  # seconds; polling faster tends to get rate limited
URL = "https://api.anthropic.com/api/oauth/usage"


def load_token():
    try:
        oauth = json.loads(CREDS.read_text())["claudeAiOauth"]
    except (OSError, KeyError, ValueError):
        return None, "no-creds"
    exp = oauth.get("expiresAt")  # epoch ms
    if exp and exp / 1000 < time.time():
        return None, "expired"
    return oauth.get("accessToken"), None


def refresh_token():
    """Let the official CLI refresh the OAuth token (we never touch the credentials ourselves).
    Throttled to once per 5 minutes so a failing refresh can't spawn processes every poll."""
    stamp = CACHE.with_name("claude-usage.refresh")
    try:
        if time.time() - stamp.stat().st_mtime < 300:
            return
    except OSError:
        pass
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")
    try:
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.touch()
        subprocess.run(
            [claude, "auth", "status"], capture_output=True, check=False, timeout=40
        )
    except (OSError, subprocess.SubprocessError):
        pass


def fetch(token):
    req = urllib.request.Request(
        URL,
        headers={
            "Authorization": f"Bearer {token}",
            "anthropic-beta": "oauth-2025-04-20",
            "Content-Type": "application/json",
            "User-Agent": "waybar-claude-usage",
        },
    )
    with urllib.request.build_opener(NoRedirect).open(req, timeout=8) as r:
        return json.load(r)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_usage(cache):
    """Caller holds the Claude snapshot lock. Throttle failed attempts too."""
    file = cache / "ai-panel-claude.json"
    attempt = cache / "ai-panel-claude.attempt"
    previous = (0, {})
    try:
        stamp, windows = json.loads(file.read_text())
        if isinstance(stamp, (float, int)) and isinstance(windows, dict):
            previous = (stamp, windows)
    except (ValueError, TypeError, OSError):
        pass
    now = time.time()
    try:
        if now - attempt.stat().st_mtime < CACHE_TTL:
            return previous
    except OSError:
        pass
    attempt.touch()
    try:
        token, error = load_token()
        if error == "expired":
            refresh_token()
            token, _ = load_token()
        if not token:
            return previous
        data = fetch(token)
        result = {}
        for key, field in [("primary", "five_hour"), ("secondary", "seven_day")]:
            w = data.get(field) or {}
            try:
                end = datetime.fromisoformat(w["resets_at"]).timestamp()
                result[key] = {
                    "resets_at": end,
                    "used_percent": float(w["utilization"]),
                }
            except (KeyError, TypeError, ValueError):
                continue
        if result:
            return now, result
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return previous
