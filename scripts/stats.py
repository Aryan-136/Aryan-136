"""Render self-hosted GitHub profile cards (no third-party stats service).

Usage: GITHUB_TOKEN=... python scripts/stats.py <user> <out_dir>
Writes stats.svg (overview) and langs.svg (top languages by bytes, public non-fork repos).
"""

from __future__ import annotations

import html
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.github.com"
BG, FG, MUTED, ACCENT, BORDER = "#1a1b27", "#c0caf5", "#9aa5ce", "#00f5d4", "#2a2e42"
LANG_COLORS = {
    "Python": "#3572A5", "Shell": "#89e051", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "HTML": "#e34c26", "CSS": "#663399", "C++": "#f34b7d", "C": "#555555", "Dockerfile": "#384d54",
    "Go": "#00ADD8", "PowerShell": "#012456", "Jinja": "#a52a22", "Makefile": "#427819",
}


def get(path: str) -> object:
    req = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json",
                                                      "User-Agent": "profile-stats"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 - fixed https API host
        return json.loads(r.read())


def collect(user: str) -> dict:
    u = get(f"/users/{user}")
    repos, page = [], 1
    while True:
        batch = get(f"/users/{user}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"] and not r.get("private")]
    langs: dict[str, int] = {}
    for r in own:
        for name, size in get(f"/repos/{user}/{r['name']}/languages").items():
            langs[name] = langs.get(name, 0) + size
    return {
        "name": u.get("name") or user, "followers": u["followers"], "public_repos": u["public_repos"],
        "stars": sum(r["stargazers_count"] for r in own), "forks": sum(r["forks_count"] for r in own),
        "since": u["created_at"][:4], "langs": sorted(langs.items(), key=lambda kv: -kv[1]),
        "updated": datetime.now(timezone.utc).strftime("%d %b %Y"),
    }


def _frame(w: int, h: int, title: str, body: str, updated: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif">
<style>.l{{opacity:0;animation:f .5s ease-out forwards}}@keyframes f{{to{{opacity:1}}}}</style>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="{BG}" stroke="{BORDER}"/>
<text x="24" y="36" font-size="17" font-weight="700" fill="{ACCENT}">{html.escape(title)}</text>
{body}
<text x="{w - 18}" y="{h - 12}" text-anchor="end" font-size="10" fill="{MUTED}">updated {updated}</text>
</svg>
"""


def stats_svg(d: dict) -> str:
    rows = [("⭐", "Total stars", d["stars"]), ("📦", "Public repositories", d["public_repos"]),
            ("🍴", "Forks of my repos", d["forks"]), ("👥", "Followers", d["followers"]),
            ("📅", "On GitHub since", d["since"])]
    body = "".join(
        f'<g class="l" style="animation-delay:{0.15 * i:.2f}s">'
        f'<text x="26" y="{74 + 26 * i}" font-size="14" fill="{FG}">{icon}  {label}</text>'
        f'<text x="300" y="{74 + 26 * i}" text-anchor="end" font-size="14" font-weight="700" fill="{FG}">{value}</text></g>'
        for i, (icon, label, value) in enumerate(rows))
    return _frame(330, 214, f"{d['name']}'s GitHub Stats", body, d["updated"])


def langs_svg(d: dict, top: int = 8) -> str:
    langs = d["langs"][:top]
    total = sum(s for _, s in langs) or 1
    x, bar = 24.0, []
    for name, size in langs:
        w = 282 * size / total
        bar.append(f'<rect x="{x:.1f}" y="52" width="{max(w, 1):.1f}" height="10" fill="{LANG_COLORS.get(name, "#8b949e")}"/>')
        x += w
    items = []
    for i, (name, size) in enumerate(langs):
        cx, cy = 26 + (i % 2) * 145, 90 + (i // 2) * 26
        items.append(
            f'<g class="l" style="animation-delay:{0.1 * i:.2f}s"><circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{LANG_COLORS.get(name, "#8b949e")}"/>'
            f'<text x="{cx + 16}" y="{cy}" font-size="12.5" fill="{FG}">{html.escape(name)} '
            f'<tspan fill="{MUTED}">{100 * size / total:.1f}%</tspan></text></g>')
    body = (f'<clipPath id="c"><rect x="24" y="52" width="282" height="10" rx="5"/></clipPath>'
            f'<g clip-path="url(#c)">{"".join(bar)}</g>{"".join(items)}')
    return _frame(330, 214, "Most Used Languages", body, d["updated"])


def main() -> int:
    user, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    d = collect(user)
    (out / "stats.svg").write_text(stats_svg(d), encoding="utf-8")
    (out / "langs.svg").write_text(langs_svg(d), encoding="utf-8")
    print(json.dumps({k: v for k, v in d.items() if k != "langs"} | {"langs": d["langs"][:8]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
