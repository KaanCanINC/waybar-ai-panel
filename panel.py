#!/usr/bin/python3
"""Waybar and PgUp share one local selection. Quota comes from Codex telemetry on disk."""

import datetime
import fcntl
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

from claude import read_usage

H = Path.home()
cache = Path(os.getenv("XDG_CACHE_HOME") or H / ".cache")
pick = cache / "ai-panel-choice"
names = {"codex": "Codex", "claude": "Claude", "antigravity": "Antigravity"}
preference = H / ".config/waybar/ai-quota"
choices = {
    "follow": "Seçili uygulamayı izle",
    "codex": "Codex",
    "claude": "Claude",
    "antigravity": "Antigravity",
}
periods = {"both": "5 saat ve haftalık", "primary": "5 saat", "secondary": "Haftalık"}


def settings():
    try:
        provider, period = preference.read_text().split()
        if provider in choices and period in periods:
            return provider, period
    except (OSError, ValueError):
        pass
    return "codex", "both"


def provider_name():
    provider = settings()[0]
    return selected() if provider == "follow" else provider


def selected():
    try:
        key = pick.read_text().splitlines()[0]
        return key if key in names else "codex"
    except (OSError, IndexError):
        return "codex"


def select(key):
    if key not in names:
        raise SystemExit("codex | claude | antigravity")
    tmp = pick.with_suffix("." + str(os.getpid()))
    tmp.write_text(f"{key}\n{time.time_ns()}\n")
    tmp.replace(pick)


ui = Path(__file__).resolve().parent / "ui"
logos = {
    "codex": "/usr/share/pixmaps/chatgpt.png",
    "claude": "/usr/share/pixmaps/claude-desktop.png",
    "antigravity": "/usr/share/pixmaps/antigravity.png",
}


def menu(title, rows, current=None):
    from html import escape

    items = []
    initial = 0
    for i, (key, name, icon, detail) in enumerate(rows):
        text = escape(name)
        if key == current:
            initial = i
            text += '   <span foreground="#70eade" size="small">●</span>'
        if detail:
            text += (
                '    <span foreground="#a4afd1" size="small">'
                + escape(detail)
                + "</span>"
            )
        path = logos.get(icon, str(ui / (icon + ".png")))
        items.append(text + "\0icon\x1f" + path)
    args = [
        "rofi",
        "-no-config",
        "-theme",
        str(ui / "panel.rasi"),
        "-dmenu",
        "-i",
        "-no-custom",
        "-show-icons",
        "-markup-rows",
        "-format",
        "i",
        "-p",
        title,
        "-selected-row",
        str(initial),
    ]
    r = subprocess.run(
        args,
        check=False,
        cwd=ui,
        input="\n".join(items) + "\n",
        text=True,
        capture_output=True,
    )
    if r.returncode or not r.stdout.strip().isdigit():
        raise SystemExit()
    return rows[int(r.stdout)][0]


def choose():
    root = H / ".config/hypr/claude-crab"
    try:
        pet = (root / "aktif").read_text().strip()
    except OSError:
        pet = "myclawd"
    old, period = settings()
    rows = [(k, v, k, "") for k, v in names.items()]
    rows += [("quota", "Kota", "quota", choices[old])]
    if (H / ".config/hypr/scripts/claude-crab.py").is_file():
        rows.append(("pet", "Maskot", "pet", pet.capitalize()))
    n = menu("AI Paneli", rows, selected())
    if n in names:
        select(n)
        return
    if n == "quota":
        provider = menu(
            "Kota kaynağı",
            [(k, v, k if k in names else "sync", "") for k, v in choices.items()],
            old,
        )
        if provider != "antigravity":
            period = menu(
                "Kota dönemi", [(k, v, "clock", "") for k, v in periods.items()], period
            )
        tmp = preference.with_suffix("." + str(os.getpid()))
        tmp.write_text(provider + " " + period + "\n")
        tmp.replace(preference)
        return
    pets = ["8bit"] + sorted(p.parent.name for p in root.glob("*/skin.json"))
    name = menu("Maskot", [(k, k.capitalize(), "pet", "") for k in pets], pet)
    subprocess.run(
        ["python3", str(H / ".config/hypr/scripts/claude-crab.py"), "--kostum", name],
        check=True,
    )


def quota():
    root = Path(os.getenv("CODEX_HOME", H / ".codex")) / "sessions"
    latest = (0, {})
    for f in sorted(
        root.glob("*/*/*/*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True
    )[:8]:
        try:
            if f.stat().st_mtime < latest[0]:
                break
            with f.open("rb") as stream:
                stream.seek(max(0, f.stat().st_size - 2097152))
                for l in reversed(stream.read().splitlines()):
                    if b'"rate_limits"' not in l:
                        continue
                    try:
                        d = json.loads(l)
                    except ValueError:
                        continue
                    if d.get("type") != "event_msg":
                        continue
                    r = d["payload"].get("rate_limits") or {}
                    if r.get("limit_id") != "codex" or not r.get("primary"):
                        continue
                    t = datetime.datetime.fromisoformat(d["timestamp"]).timestamp()
                    if t > latest[0]:
                        latest = (t, r)
                    break
        except (OSError, ValueError, KeyError):
            continue
    return latest


def activity():
    # Do not persist prompt contents. Only send a time-limited state to the pet.
    if (
        selected() != "codex"
        or not (H / ".config/hypr/scripts/claude-crab.py").is_file()
    ):
        return
    now = time.time()
    for f in sorted(
        (Path(os.getenv("CODEX_HOME", H / ".codex")) / "sessions").glob(
            "*/*/*/*.jsonl"
        ),
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )[:3]:
        if now - f.stat().st_mtime > 600:
            break
        try:
            with f.open("rb") as stream:
                stream.seek(max(0, f.stat().st_size - 262144))
                for line in reversed(stream.read().splitlines()):
                    if b'"type":"event_msg"' not in line:
                        continue
                    d = json.loads(line)
                    e = d["payload"].get("type")
                    state = {
                        "task_started": "working",
                        "task_complete": "done",
                        "turn_aborted": "idle",
                        "token_count": "working",
                        "item_completed": "working",
                    }.get(e)
                    if not state:
                        continue
                    ts = datetime.datetime.fromisoformat(d["timestamp"]).timestamp()
                    target = cache / "hypr-claude-pet/sessions/codex-panel"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    tmp = target.with_suffix("." + str(os.getpid()) + ".tmp")
                    tmp.write_text(f"{state} {ts}")
                    tmp.replace(target)
                    return
        except (OSError, ValueError, KeyError):
            continue


def countdown(seconds):
    rest = max(0, math.ceil(seconds))
    parts = []
    for unit, scale in [("D", 86400), ("H", 3600), ("M", 60), ("S", 1)]:
        amount, rest = divmod(rest, scale)
        if amount:
            parts.append(f"{amount}{unit}")
    return " ".join(parts) or "0S"


def display(key, period, stamp, r, now):
    rows = []
    values = []
    for k, title in [("primary", "5 saat"), ("secondary", "Haftalık")]:
        if period not in ("both", k):
            continue
        w = r.get(k) or {}
        end = w.get("resets_at") or 0
        v = w.get("used_percent")
        if (
            not all(isinstance(x, (int, float)) and math.isfinite(x) for x in (end, v))
            or end <= now
        ):
            continue
        values.append(v)
        rows.append(f"{title}   %{v:.0f}   ↻  {countdown(end - now)}")
    peak = max(values, default=0)
    label = "critical" if peak >= 90 else "warning" if peak >= 75 else "ok"
    text = f"{values[0]:.0f}%" if values else "—"
    if not values:
        label = "stale"
        rows = [
            "Kota bağlı değil" if key == "antigravity" else "Güncel kota verisi yok"
        ]
    elif now - stamp > 900:
        label = "stale"
        text += " ~"
    return dict(text=text, tooltip="\n".join(rows), **{"class": [key, label]})


def snapshot(key):
    # Share the slow local scan between monitors, while formatting the timer every second.
    file = cache / ("ai-panel-" + key + ".json")
    with (cache / ("ai-panel-" + key + ".lock")).open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            try:
                return json.loads(file.read_text())
            except (OSError, ValueError):
                return (0, {})
        try:
            if time.time() - file.stat().st_mtime < 5:
                return json.loads(file.read_text())
        except (ValueError, OSError):
            pass
        activity()
        stamp, r = (
            quota()
            if key == "codex"
            else read_usage(cache)
            if key == "claude"
            else (0, {})
        )
        safe = {
            k: {t: w.get(t) for t in ("used_percent", "resets_at")}
            for k, w in r.items()
            if k in ("primary", "secondary") and isinstance(w, dict)
        }
        tmp = file.with_suffix(".new")
        tmp.write_text(json.dumps([stamp, safe]))
        tmp.replace(file)
        return stamp, safe


def status():
    key = provider_name()
    stamp, r = snapshot(key)
    print(
        json.dumps(
            display(key, settings()[1], stamp, r, time.time()), ensure_ascii=False
        )
    )


def usage_page():
    url = {
        "codex": "https://chatgpt.com/codex/settings/usage",
        "claude": "https://claude.ai/settings/usage",
    }.get(provider_name())
    if url:
        subprocess.run(["xdg-open", url], check=False)
    else:
        choose()


if __name__ == "__main__":
    os.umask(0o077)
    cache.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "choose"
    if cmd == "status":
        status()
    elif cmd == "choose":
        choose()
    elif cmd == "usage":
        usage_page()
    elif (
        cmd == "quota"
        and len(sys.argv) == 4
        and sys.argv[2] in choices
        and sys.argv[3] in periods
    ):
        preference.parent.mkdir(parents=True, exist_ok=True)
        preference.write_text(" ".join(sys.argv[2:]) + "\n")
    elif cmd in names:
        select(cmd)
    else:
        print(
            "ai-panel [status | choose | usage | codex | claude | antigravity | quota <codex|claude|follow|antigravity> <both|primary|secondary>]"
        )
        sys.exit(0 if cmd in ("-h", "--help") else 2)
