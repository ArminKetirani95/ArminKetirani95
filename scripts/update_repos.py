#!/usr/bin/env python3
"""Regenerate the public repository cards from GitHub REST metadata."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CARDS = (
    ("ArminKetirani95/playwright", "End-to-end test automation", ""),
    ("Aketirani/active-noise-cancellation", "Adaptive noise cancellation", "Shared with Aria"),
)
COLORS = {
    "MATLAB": "#e16737", "JavaScript": "#f1e05a", "HTML": "#e34c26",
    "Python": "#3572a5", "Shell": "#89e051", "TypeScript": "#3178c6",
    "CSS": "#563d7c", "PowerShell": "#012456", "Other": "#8b949e",
}


def fetch(path: str) -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ArminKetirani95-profile-cards"}
    req = Request("https://api.github.com/repos/" + path, headers=headers)
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def render(name: str, description: str, stars: int, languages: dict, credit: str = "") -> str:
    if stars < 0 or not languages or any(not isinstance(n, int) or n < 0 for n in languages.values()):
        raise ValueError("Invalid repository statistics")
    ranked = sorted(((k, v) for k, v in languages.items() if v > 0), key=lambda x: -x[1])
    total = sum(v for _, v in ranked)
    if not total:
        raise ValueError("No language bytes")
    if len(ranked) > 3:
        ranked = ranked[:2] + [("Other", sum(v for _, v in ranked[2:]))]
    rects, legend = [], []
    x = 20.0
    for i, (lang, amount) in enumerate(ranked):
        width = 310 * amount / total
        color = COLORS.get(lang, "#8b949e")
        rects.append(f'<rect x="{x:.3f}" y="84" width="{width:.3f}" height="8" fill="{color}"/>')
        x += width
        lx = 20 + i * (310 / len(ranked))
        label = f"{lang} {amount / total:.1%}"
        legend.append(f'<circle cx="{lx + 4:.2f}" cy="110" r="4" fill="{color}"/><text x="{lx + 14:.2f}" y="114" font-size="10.5" fill="#57606a">{escape(label)}</text>')
    aria = f"{name}: {description}. {stars} stars. " + ", ".join(f"{l} {v / total:.1%}" for l, v in ranked)
    credit_text = f'<text x="20" y="74" font-size="10.5" fill="#57606a">{escape(credit)}</text>' if credit else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="350" height="130" viewBox="0 0 350 130" role="img" aria-label="{escape(aria, quote=True)}">
<title>{escape(aria)}</title>
<rect x=".5" y=".5" width="349" height="129" rx="12" fill="#ffffff" stroke="#d0d7de"/>
<g font-family="Arial, Helvetica, sans-serif">
<g transform="translate(20 21)" fill="none" stroke="#57606a" stroke-width="1.7" stroke-linejoin="round"><path d="M2 1h13v17H2Q0 18 0 15V4Q0 1 2 1Z M3 14h12 M6 1v6l2-1 2 1V1"/></g>
<text x="47" y="34" fill="#0969da" font-size="14.5" font-weight="700">{escape(name)}</text>
<text x="330" y="34" fill="#9a6700" text-anchor="end" font-size="14" font-weight="700">★ {stars}</text>
<text x="20" y="62" fill="#24292f" font-size="13">{escape(description)}</text>
{credit_text}
{''.join(rects)}
{''.join(legend)}
</g></svg>
'''


def main():
    cards = []
    for repo, desc, credit in CARDS:
        metadata = fetch(repo)
        if metadata.get("private") or metadata.get("visibility") != "public":
            raise ValueError(f"{repo} is not publicly visible")
        name = metadata["name"]
        svg = render(name, desc, metadata["stargazers_count"], fetch(repo + "/languages"), credit)
        cards.append((ROOT / "images" / "repos" / (name + "-light.svg"), svg))
    for path, svg in cards:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(svg, encoding="utf-8")
        temp.replace(path)
        print(f"Updated {path.name}")


if __name__ == "__main__":
    main()
