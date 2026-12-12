#!/usr/bin/env python3
"""Monthly work-pattern scorecard from Claude Code prompt history (no model, no network).

  python3 metrics.py [--days 30] [--tooling build-rite,conductor] [--out ~/.claude/retro]
  python3 metrics.py --selftest

Reads ~/.claude/history.jsonl. Writes <out>/<YYYY-MM-DD>.json (the scorecard) and
<out>/prompts-<YYYY-MM-DD>.txt (the window's prompts, one per line, for the reader agents),
then prints the scorecard as markdown with the change from the previous scorecard.
Everything stays under <out>; nothing is printed that contains prompt text or secrets.
"""
import argparse, collections, datetime as dt, json, os, re, statistics as st, sys
from pathlib import Path

ACK = re.compile(r"^(y|yes|ok|okay|go|go ahead|continue|proceed|do it|sure|next|done|k|approve|push|merge|post|fix|pr)\W*$", re.I)
SECRET = re.compile(r"(AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|xox[abpr]-[A-Za-z0-9-]{10,}|mb_[A-Za-z0-9+/=]{20,}"
                    r"|-----BEGIN [A-Z ]*PRIVATE KEY|(?:password|passwd|secret|api[_-]?key)\s*[:=]\s*\S{8,})", re.I)
# Higher is worse for every metric except prompts/active_days; the table marks direction.
LOWER_IS_BETTER = {"approvals", "approvals_pct", "after_8pm_pct", "weekend_pct", "sessions_per_day", "switch_pct",
                   "duplicates", "short_sessions_pct", "tooling_pct", "secrets"}


def load(path):
    rows = []
    for line in Path(path).expanduser().read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("timestamp"):
            rows.append({"t": dt.datetime.fromtimestamp(r["timestamp"] / 1000), "p": os.path.basename(r.get("project", "")),
                         "s": r.get("sessionId"), "d": (r.get("display") or "").strip()})
    return sorted(rows, key=lambda r: r["t"])


def score(rows, tooling=()):
    n = len(rows) or 1
    pct = lambda k: round(100 * k / n, 1)
    by_day = collections.defaultdict(list)
    for r in rows:
        by_day[r["t"].date()].append(r)
    active_h = [sum(min((b["t"] - a["t"]).total_seconds(), 1800) for a, b in zip(rs, rs[1:])) / 3600 for rs in by_day.values()]
    pairs = list(zip(rows, rows[1:]))
    sessions = collections.Counter(r["s"] for r in rows)
    projects = collections.Counter(r["p"] for r in rows)
    secrets = [r for r in rows if SECRET.search(r["d"])]
    approvals = sum(bool(ACK.match(r["d"])) for r in rows)
    return {
        "prompts": len(rows),
        "active_days": len(by_day),
        "active_hours_per_day": round(st.median(active_h), 1) if active_h else 0,
        "approvals": approvals,
        "approvals_pct": pct(approvals),
        "after_8pm_pct": pct(sum(r["t"].hour >= 20 or r["t"].hour < 6 for r in rows)),
        "weekend_pct": pct(sum(r["t"].weekday() >= 5 for r in rows)),
        "sessions_per_day": st.median(len({r["s"] for r in rs}) for rs in by_day.values()) if by_day else 0,
        "switch_pct": pct(sum(a["p"] != b["p"] and (b["t"] - a["t"]).total_seconds() < 600 for a, b in pairs)),
        "duplicates": sum(a["d"][:60] == b["d"][:60] and len(a["d"]) > 10 for a, b in pairs),
        "short_sessions_pct": round(100 * sum(v <= 2 for v in sessions.values()) / (len(sessions) or 1), 1),
        "tooling_pct": pct(sum(r["p"] in tooling for r in rows)),
        "secrets": len(secrets),
        "secret_hits": [f"{r['t']:%Y-%m-%d %H:%M} [{r['p']}]" for r in secrets],  # where, never what
        "top_projects": projects.most_common(8),
    }


def table(cur, prev):
    out = ["| Metric | Now | Last | Change |", "|---|---:|---:|---|"]
    for k, v in cur.items():
        if isinstance(v, list):
            continue
        p = prev.get(k) if prev else None
        if p is None or p == v:
            mark = "" if p is None else "="
        else:
            better = (v < p) == (k in LOWER_IS_BETTER)
            mark = f"{'better' if better else 'worse'} ({v - p:+g})"
        out.append(f"| {k} | {v} | {'' if p is None else p} | {mark} |")
    return "\n".join(out)


def main(argv):
    a = argparse.ArgumentParser()
    a.add_argument("--days", type=int, default=30)
    a.add_argument("--tooling", default="", help="comma-separated project dirs that are your own tooling")
    a.add_argument("--history", default="~/.claude/history.jsonl")
    a.add_argument("--out", default="~/.claude/retro")
    a.add_argument("--today", help=argparse.SUPPRESS)
    a.add_argument("--selftest", action="store_true")
    o = a.parse_args(argv)
    if o.selftest:
        return selftest()
    today = dt.date.fromisoformat(o.today) if o.today else dt.date.today()
    since = dt.datetime.combine(today - dt.timedelta(days=o.days), dt.time())
    rows = [r for r in load(o.history) if r["t"] >= since]
    out = Path(o.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    prev_files = sorted(f for f in out.glob("????-??-??.json") if f.stem < today.isoformat())
    prev = json.loads(prev_files[-1].read_text())["score"] if prev_files else None
    cur = score(rows, {t.strip() for t in o.tooling.split(",") if t.strip()})
    (out / f"{today}.json").write_text(json.dumps({"date": str(today), "days": o.days, "score": cur}, indent=1, default=str))
    with open(out / f"prompts-{today}.txt", "w") as f:
        for r in rows:
            f.write(f"{r['t']:%m-%d %H:%M} [{r['p']}] {r['d'][:600].replace(chr(10), ' ')}\n")
    os.chmod(out / f"prompts-{today}.txt", 0o600)
    print(f"# Retro scorecard {today} (last {o.days} days{', vs ' + prev_files[-1].stem if prev_files else ''})\n")
    print(table(cur, prev))
    print(f"\nTop projects: {', '.join(f'{p} {c}' for p, c in cur['top_projects'])}")
    if cur["secrets"]:
        print(f"\nCredential-like strings in {cur['secrets']} prompts: {'; '.join(cur['secret_hits'])} — rotate them.")
    print(f"\nPrompts file: {out / f'prompts-{today}.txt'}")


def selftest():
    import tempfile
    base = dt.datetime(2026, 12, 5, 21, 0).timestamp() * 1000  # a Saturday, 9pm
    hist = [{"timestamp": base + i * 60000, "project": f"/x/{p}", "sessionId": s, "display": d} for i, (p, s, d) in enumerate([
        ("app", "a", "Fix the login bug in auth.py"), ("app", "a", "go"), ("app", "a", "go"),
        ("build-rite", "b", "tweak the statusline colours please"), ("build-rite", "b", "tweak the statusline colours please"),
        ("app", "c", "use key " + "AKIA" + "Q" * 16 + " for this"),
    ])]
    with tempfile.TemporaryDirectory() as d:
        h = Path(d) / "h.jsonl"
        h.write_text("\n".join(json.dumps(x) for x in hist) + "\nnot json\n")
        rows = load(h)
        s = score(rows, {"build-rite"})
        assert s["prompts"] == 6 and s["approvals"] == 2, s
        assert s["after_8pm_pct"] == 100 and s["weekend_pct"] == 100, s
        assert s["duplicates"] == 1, s  # the repeated statusline prompt; short acks like "go" don't count
        assert s["tooling_pct"] == 33.3 and s["secrets"] == 1, s
        assert "AKIA" not in json.dumps(s), "secret value must never be stored"
        assert s["switch_pct"] == 33.3, s  # app→build-rite and build-rite→app within 10 min
        t = table(s, {**s, "approvals": 5})
        assert "better (-3)" in t, t
        main(["--history", str(h), "--out", d, "--today", "2026-12-06", "--days", "30"])
        assert (Path(d) / "2026-12-06.json").exists() and (Path(d) / "prompts-2026-12-06.txt").exists()
    print("selftest ok")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
