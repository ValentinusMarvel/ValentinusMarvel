#!/usr/bin/env python3
"""
ValentinusMarvel GitHub Profile: Dynamic Adaptive Dark/Light SVG & Strict-Grid Snake Engine.
Zero external dependencies (Python 3 standard library only).
Generates adaptive Dark + Light SVGs including a custom strictly-in-bounds
53x7 Contribution Snake animation from live GitHub GraphQL telemetry.
"""

from __future__ import annotations

from collections import deque
import datetime as dt
import html
import json
import math
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "data" / "profile_config.json"
OUT_DIR = ROOT / "assets" / "generated"

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"
FONT_MONO = "'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

THEMES: dict[str, dict[str, Any]] = {
    "light": {
        "paper": "#F4F1EA",
        "paper_alt": "#EAE5DA",
        "ink": "#141413",
        "ink_sub": "#4A4944",
        "ink_muted": "#7A766D",
        "rule": "#141413",
        "rule_soft": "#CFC9BC",
        "invert_bg": "#141413",
        "invert_fg": "#F4F1EA",
        "invert_sub": "#B8B3A8",
        "invert_muted": "#8A857B",
        "invert_rule": "#2E2D2A",
        "accents": {
            "crimson": {"bg": "#D93829", "fg": "#FAF8F4", "sub": "#FCDAD6", "ink": "#D93829"},
            "cobalt": {"bg": "#2352C4", "fg": "#FAF8F4", "sub": "#D6E3FF", "ink": "#2352C4"},
            "ochre": {"bg": "#E29E1B", "fg": "#141413", "sub": "#473106", "ink": "#B57907"},
            "jade": {"bg": "#0F766E", "fg": "#FAF8F4", "sub": "#CCFBF1", "ink": "#0F766E"},
        },
        "bar_normal": "#252422",
        "bar_zero": "#DCD6C9",
        "bar_peak": "#D93829",
        "snake_empty": "#E3DDD1",
        "snake_levels": ("#E8B954", "#4A7AE6", "#169087", "#D93829"),
        "snake_head": "#141413",
        "snake_body": ("#262522", "#3A3934", "#52504A", "#6D6A62", "#88847B"),
        "snake_eye": "#F4F1EA",
        "snake_flash": "#FFFFFF",
        "lang_palette": {
            "C#": "#0F766E",
            "Python": "#D93829",
            "TypeScript": "#2352C4",
            "PHP": "#6D4C9E",
            "JavaScript": "#D9910F",
            "CSS": "#3A7CA5",
            "Java": "#C45B28",
            "ShaderLab": "#9E3B6E",
            "HLSL": "#B84A39",
            "Rust": "#8C4A27",
            "Go": "#0E7490",
            "Kotlin": "#7C3AED",
        },
    },
    "dark": {
        "paper": "#15161A",
        "paper_alt": "#1D1F25",
        "ink": "#F2EFE9",
        "ink_sub": "#B3AFA6",
        "ink_muted": "#7C7971",
        "rule": "#3A3D47",
        "rule_soft": "#282A33",
        "invert_bg": "#F2EFE9",
        "invert_fg": "#141413",
        "invert_sub": "#4A4944",
        "invert_muted": "#75726A",
        "invert_rule": "#D4CFC4",
        "accents": {
            "crimson": {"bg": "#E84535", "fg": "#FFFFFF", "sub": "#FFDAD6", "ink": "#F15B4C"},
            "cobalt": {"bg": "#3668E8", "fg": "#FFFFFF", "sub": "#DBE7FF", "ink": "#5E8BFF"},
            "ochre": {"bg": "#E8AA24", "fg": "#141413", "sub": "#453105", "ink": "#F0B83A"},
            "jade": {"bg": "#159A8E", "fg": "#0C1514", "sub": "#0E3632", "ink": "#2CC5B6"},
        },
        "bar_normal": "#9A968D",
        "bar_zero": "#252731",
        "bar_peak": "#F15B4C",
        "snake_empty": "#22252E",
        "snake_levels": ("#E8AA24", "#4D7EF2", "#1BB3A5", "#F15B4C"),
        "snake_head": "#F2EFE9",
        "snake_body": ("#DBD7CE", "#BEB9AF", "#9F9A90", "#817C73", "#656159"),
        "snake_eye": "#141413",
        "snake_flash": "#F2EFE9",
        "lang_palette": {
            "C#": "#2CC5B6",
            "Python": "#F15B4C",
            "TypeScript": "#5E8BFF",
            "PHP": "#A78BFA",
            "JavaScript": "#F0B83A",
            "CSS": "#60A5FA",
            "Java": "#FB8C50",
            "ShaderLab": "#E879A9",
            "HLSL": "#F87171",
            "Rust": "#EA7D4B",
            "Go": "#22D3EE",
            "Kotlin": "#C084FC",
        },
    },
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            weekday
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        name
        isPrivate
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def approx_w(text: str, size: float, mono: bool = False) -> float:
    return len(text) * size * (0.61 if mono else 0.55)


def get_github_token() -> str | None:
    for env_key in ("PROFILE_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    try:
        res = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return None


def fetch_github_stats(username: str, token: str | None) -> dict[str, Any]:
    if not token:
        raise RuntimeError("No GitHub token found (set PROFILE_TOKEN / GITHUB_TOKEN or log in via gh CLI).")

    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "swiss-popink-profile-generator",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"GitHub GraphQL HTTP {exc.code}: {detail}") from exc

    if "errors" in body:
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")
    return body["data"]["user"]


def compute_calendar_metrics(weeks: list[dict[str, Any]]) -> tuple[int, int, list[int], list[dict[str, Any]]]:
    days: list[tuple[str, int]] = []
    weekly_totals: list[int] = []
    grid_cells: list[dict[str, Any]] = []

    for wi, week in enumerate(weeks):
        w_sum = 0
        for day in week.get("contributionDays", []):
            cnt = int(day.get("contributionCount", 0))
            wd = int(day.get("weekday", 0))
            days.append((day["date"], cnt))
            w_sum += cnt
            grid_cells.append({"col": wi, "row": wd, "count": cnt, "date": day["date"]})
        weekly_totals.append(w_sum)

    longest = 0
    running = 0
    for _, cnt in days:
        if cnt > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    current = 0
    if days:
        idx = len(days) - 1
        if days[idx][1] == 0 and idx > 0 and days[idx - 1][1] > 0:
            idx -= 1
        while idx >= 0 and days[idx][1] > 0:
            current += 1
            idx -= 1

    return current, longest, weekly_totals[-16:], grid_cells


def process_metrics(user: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    contrib = user["contributionsCollection"]
    cal = contrib["contributionCalendar"]
    weeks = cal.get("weeks", [])
    current_streak, longest_streak, last_16_weeks, grid_cells = compute_calendar_metrics(weeks)

    repos = user["repositories"]["nodes"]
    has_private_repos = any(r.get("isPrivate") for r in repos)
    repo_stars: dict[str, int] = {}
    total_stars = 0
    lang_bytes: dict[str, int] = {}

    for repo in repos:
        name = repo["name"]
        stars = int(repo.get("stargazerCount", 0))
        repo_stars[name] = stars
        total_stars += stars
        for edge in repo.get("languages", {}).get("edges", []):
            lname = edge["node"]["name"]
            size = int(edge["size"])
            if lname == "Jupyter Notebook":
                lang_bytes["Python"] = lang_bytes.get("Python", 0) + int(size * 0.22)
            elif lname == "Blade":
                lang_bytes["PHP"] = lang_bytes.get("PHP", 0) + size
            elif lname in ("Batchfile", "Shell", "PowerShell", "Dockerfile"):
                continue
            else:
                lang_bytes[lname] = lang_bytes.get(lname, 0) + size

    if not has_private_repos:
        for lname, size in config.get("private_language_snapshot", {}).items():
            lang_bytes[lname] = lang_bytes.get(lname, 0) + int(size)

    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top_raw = sorted_langs[:8]
    total_bytes = sum(v for _, v in top_raw) or 1
    top_languages = [
        {"name": name, "bytes": size, "pct": (size / total_bytes) * 100.0}
        for name, size in top_raw
    ]

    total_commits = int(contrib.get("totalCommitContributions", 0)) + int(
        contrib.get("restrictedContributionsCount", 0)
    )
    repo_count = max(int(user["repositories"]["totalCount"]), len(repos))
    if not has_private_repos:
        repo_count = max(repo_count, len(repos) + 3)

    active_days = sum(1 for c in grid_cells if c["count"] > 0)
    max_day = max((c["count"] for c in grid_cells), default=0)

    return {
        "updated_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "total_contributions": int(cal.get("totalContributions", 0)),
        "total_commits": total_commits,
        "total_prs": int(contrib.get("totalPullRequestContributions", 0)),
        "repo_count": repo_count,
        "total_stars": total_stars,
        "followers": int(user.get("followers", {}).get("totalCount", 0)),
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "weekly_16": last_16_weeks,
        "top_languages": top_languages,
        "repo_stars": repo_stars,
        "has_private_scope": has_private_repos,
        "grid_weeks": len(weeks),
        "active_days": active_days,
        "max_day": max_day,
        "grid_cells": grid_cells,
    }


def render_section_header(index: str, title: str, right_note: str, mode: str) -> str:
    t = THEMES[mode]
    crimson = t["accents"]["crimson"]["ink"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="44" viewBox="0 0 880 44" role="img" aria-label="{esc(title)}">
  <rect x="0" y="21" width="8" height="8" fill="{crimson}"/>
  <text x="16" y="29" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" fill="{t['ink_muted']}">{esc(index)}</text>
  <text x="42" y="29.5" font-family="{FONT_SANS}" font-size="14.5" font-weight="700" letter-spacing="-0.2" fill="{t['ink']}">{esc(title)}</text>
  <text x="880" y="29" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{t['ink_muted']}">{esc(right_note)}</text>
  <line x1="0" y1="40" x2="880" y2="40" stroke="{t['rule']}" stroke-width="1.5"/>
</svg>
"""


def _build_masthead_parallax_layers(
    metrics: dict[str, Any],
    t: dict[str, Any],
    mode: str,
    horizon_y: float = 216.0,
) -> tuple[str, str, str, str]:
    """
    Build 4 seamless horizontal parallax layers (TILE_W = 576px, duplicated at x=0 and x=576)
    driven directly by the user's real 16-week contribution counts.
    """
    tile_w = 576.0
    weekly = metrics.get("weekly_16") or [0] * 16
    if len(weekly) < 16:
        weekly = ([0] * (16 - len(weekly))) + list(weekly)
    else:
        weekly = list(weekly[-16:])
    peak = max(max(weekly), 1)
    peak_idx = weekly.index(max(weekly))
    sqrt_peak = math.sqrt(peak)

    if mode == "light":
        far_grid = "#DDD7C9"
        sky_front = "#E2DCD0"
        sky_side = "#D3CCC0"
        sky_top = "#ECE7DC"
        sky_stroke = "#C5BEB0"
        near_wire = "#9A9488"
        tick_col = "#7A766D"
    else:
        far_grid = "#22252F"
        sky_front = "#1F232E"
        sky_side = "#181B24"
        sky_top = "#2E3343"
        sky_stroke = "#3A4054"
        near_wire = "#585E73"
        tick_col = "#797E90"

    crimson_bg = t["accents"]["crimson"]["bg"]
    cobalt_bg = t["accents"]["cobalt"]["bg"]
    ochre_bg = t["accents"]["ochre"]["bg"]
    jade_bg = t["accents"]["jade"]["bg"]

    # Layer 1 (56s, far drafting grid every 48px -> 12 cols = 576px)
    l1_parts: list[str] = []
    for rep in (0.0, tile_w):
        for i in range(12):
            gx = rep + i * 48.0
            l1_parts.append(
                f'<line x1="{gx:.1f}" y1="34" x2="{gx:.1f}" y2="{horizon_y:.1f}" stroke="{far_grid}" stroke-width="1"/>'
            )
    layer1 = "".join(l1_parts)

    # Layer 2 (32s, commit-driven 16-week isometric skyline -> 16 * 36px = 576px)
    l2_parts: list[str] = []
    col_step = 36.0
    fw = 22.0  # front face width
    sw = 8.0   # oblique depth side width
    dy = 4.5   # isometric bevel drop
    for rep in (0.0, tile_w):
        for i, val in enumerate(weekly):
            bx = rep + i * col_step + 3.0
            if val <= 0:
                bh = 9.0
            else:
                bh = 13.0 + (math.sqrt(val) / sqrt_peak) * 62.0
            top_y = horizon_y - bh
            is_peak = (i == peak_idx and val > 0)
            cap_fill = crimson_bg if is_peak else sky_top
            front_fill = sky_front
            side_fill = sky_side

            # Front face
            l2_parts.append(
                f'<rect x="{bx:.1f}" y="{top_y:.1f}" width="{fw:.1f}" height="{bh:.1f}" fill="{front_fill}" stroke="{sky_stroke}" stroke-width="0.8"/>'
            )
            # Isometric right depth face
            p_side = (
                f"{bx + fw:.1f},{top_y:.1f} "
                f"{bx + fw + sw:.1f},{top_y - dy:.1f} "
                f"{bx + fw + sw:.1f},{horizon_y - dy:.1f} "
                f"{bx + fw:.1f},{horizon_y:.1f}"
            )
            l2_parts.append(
                f'<polygon points="{p_side}" fill="{side_fill}" stroke="{sky_stroke}" stroke-width="0.8"/>'
            )
            # Isometric top roof cap
            p_top = (
                f"{bx:.1f},{top_y:.1f} "
                f"{bx + sw:.1f},{top_y - dy:.1f} "
                f"{bx + fw + sw:.1f},{top_y - dy:.1f} "
                f"{bx + fw:.1f},{top_y:.1f}"
            )
            l2_parts.append(
                f'<polygon points="{p_top}" fill="{cap_fill}" stroke="{sky_stroke}" stroke-width="0.8"/>'
            )
            if is_peak:
                # Subtle architectural spire on peak contribution week
                mx = bx + fw / 2 + sw / 2
                l2_parts.append(
                    f'<line x1="{mx:.1f}" y1="{top_y - dy:.1f}" x2="{mx:.1f}" y2="{top_y - dy - 16:.1f}" stroke="{crimson_bg}" stroke-width="1.2"/>'
                )
                l2_parts.append(
                    f'<circle cx="{mx:.1f}" cy="{top_y - dy - 17:.1f}" r="2.2" fill="{crimson_bg}"/>'
                )
    layer2 = "".join(l2_parts)

    # Layer 3 (19s, mid-near floating spatial wireframes & low architectural accents)
    l3_specs = [
        (56.0, 188.0, 14.0, cobalt_bg, "cube"),
        (178.0, 198.0, 18.0, ochre_bg, "monolith"),
        (294.0, 178.0, 12.0, jade_bg, "cube"),
        (410.0, 194.0, 22.0, crimson_bg, "monolith"),
        (518.0, 184.0, 13.0, cobalt_bg, "cube"),
    ]
    l3_parts: list[str] = []
    for rep in (0.0, tile_w):
        for sx, sy, sz, acc_col, kind in l3_specs:
            x = rep + sx
            if kind == "cube":
                # Small minimalist wireframe isometric cube floating above horizon
                r = sz
                dx = r * 0.86
                dyc = r * 0.48
                pts = (
                    f"{x:.1f},{sy - r:.1f} {x + dx:.1f},{sy - dyc:.1f} {x + dx:.1f},{sy + dyc:.1f} "
                    f"{x:.1f},{sy + r:.1f} {x - dx:.1f},{sy + dyc:.1f} {x - dx:.1f},{sy - dyc:.1f}"
                )
                l3_parts.append(
                    f'<g opacity="0.65">'
                    f'<polygon points="{pts}" fill="none" stroke="{near_wire}" stroke-width="1"/>'
                    f'<polyline points="{x - dx:.1f},{sy - dyc:.1f} {x:.1f},{sy:.1f} {x + dx:.1f},{sy - dyc:.1f}" fill="none" stroke="{near_wire}" stroke-width="0.9"/>'
                    f'<line x1="{x:.1f}" y1="{sy:.1f}" x2="{x:.1f}" y2="{sy + r:.1f}" stroke="{near_wire}" stroke-width="0.9"/>'
                    f'<circle cx="{x:.1f}" cy="{sy:.1f}" r="2" fill="{acc_col}"/>'
                    f"</g>"
                )
            else:
                # Crisp low architectural accent plinth anchored to horizon
                mh = sz
                l3_parts.append(
                    f'<g opacity="0.72">'
                    f'<rect x="{x:.1f}" y="{horizon_y - mh:.1f}" width="12" height="{mh:.1f}" fill="none" stroke="{near_wire}" stroke-width="1"/>'
                    f'<rect x="{x:.1f}" y="{horizon_y - mh:.1f}" width="12" height="3.5" fill="{acc_col}"/>'
                    f"</g>"
                )
    layer3 = "".join(l3_parts)

    # Layer 4 (11s, fast foreground Swiss survey ticks & crosshairs along horizon rail)
    l4_parts: list[str] = []
    for rep in (0.0, tile_w):
        for i in range(12):
            tx = rep + i * 48.0
            major = (i % 3 == 0)
            th = 6.5 if major else 3.5
            l4_parts.append(
                f'<line x1="{tx:.1f}" y1="{horizon_y:.1f}" x2="{tx:.1f}" y2="{horizon_y - th:.1f}" stroke="{tick_col}" stroke-width="{1.1 if major else 0.8}" opacity="0.75"/>'
            )
            if major:
                # Tiny Swiss crosshair hovering cleanly along foreground band
                cy = horizon_y - 14.0
                l4_parts.append(
                    f'<g stroke="{tick_col}" stroke-width="0.9" opacity="0.55">'
                    f'<line x1="{tx + 20:.1f}" y1="{cy:.1f}" x2="{tx + 26:.1f}" y2="{cy:.1f}"/>'
                    f'<line x1="{tx + 23:.1f}" y1="{cy - 3:.1f}" x2="{tx + 23:.1f}" y2="{cy + 3:.1f}"/>'
                    f"</g>"
                )
    layer4 = "".join(l4_parts)
    return layer1, layer2, layer3, layer4


def render_masthead(config: dict[str, Any], metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    crimson = t["accents"]["crimson"]
    w, h = 880, 304
    top_h = 34
    split_x = 572
    horizon_y = 216.0
    row_h = (h - top_h) / 3  # 90.0

    layer1, layer2, layer3, layer4 = _build_masthead_parallax_layers(
        metrics, t, mode, horizon_y=horizon_y
    )

    # Right 3 stacked discipline cells
    right_rows: list[str] = []
    for i, disc in enumerate(config["disciplines"]):
        ry = top_h + i * row_h
        is_inv = disc["style"] == "invert"
        acc = t["accents"][disc["accent"]]
        bg = t["invert_bg"] if is_inv else t["paper"]
        fg = t["invert_fg"] if is_inv else t["ink"]
        sub = t["invert_sub"] if is_inv else t["ink_sub"]
        idx_color = acc["ink"] if not is_inv else crimson["ink"]
        bar_color = acc["bg"]
        border_top = f'<line x1="{split_x}" y1="{ry:.1f}" x2="{w}" y2="{ry:.1f}" stroke="{t["rule_soft"]}" stroke-width="1"/>' if i > 0 else ""

        right_rows.append(
            f'<g>'
            f'<rect x="{split_x}" y="{ry:.1f}" width="{w - split_x}" height="{row_h:.1f}" fill="{bg}"/>'
            f'<rect x="{split_x}" y="{ry:.1f}" width="5" height="{row_h:.1f}" fill="{bar_color}"/>'
            f'{border_top}'
            f'<text x="{split_x + 22}" y="{ry + 28:.1f}" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="{idx_color}">{esc(disc["index"])}</text>'
            f'<text x="{split_x + 22}" y="{ry + 50:.1f}" font-family="{FONT_SANS}" font-size="15.5" font-weight="700" letter-spacing="-0.2" fill="{fg}">{esc(disc["title"])}</text>'
            f'<text x="{split_x + 22}" y="{ry + 71:.1f}" font-family="{FONT_SANS}" font-size="11.8" fill="{sub}">{esc(disc["summary"])}</text>'
            f'</g>'
        )

    stmt_svg = "".join(
        f'<text x="32" y="{248 + i * 20}" font-family="{FONT_SANS}" font-size="13.5" fill="{t["ink_sub"]}">{esc(line)}</text>'
        for i, line in enumerate(config["statement_lines"])
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(config['display_name'])} Swiss Editorial Parallax Masthead">
  <defs>
    <clipPath id="mh-clip">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2"/>
    </clipPath>
    <clipPath id="mh-sky-clip">
      <rect x="1" y="{top_h}" width="{split_x - 1}" height="{horizon_y - top_h:.1f}"/>
    </clipPath>
    <style>
      @keyframes slowSpin {{
        from {{ transform: rotate(0deg); }}
        to {{ transform: rotate(360deg); }}
      }}
      @keyframes revSpin {{
        from {{ transform: rotate(360deg); }}
        to {{ transform: rotate(0deg); }}
      }}
      @keyframes pan576 {{
        from {{ transform: translateX(0px); }}
        to {{ transform: translateX(-576px); }}
      }}
      .orbit-cw {{ animation: slowSpin 34s linear infinite; transform-origin: 472px 110px; }}
      .orbit-ccw {{ animation: revSpin 22s linear infinite; transform-origin: 472px 110px; }}
      .px-l1 {{ animation: pan576 56s linear infinite; }}
      .px-l2 {{ animation: pan576 32s linear infinite; }}
      .px-l3 {{ animation: pan576 19s linear infinite; }}
      .px-l4 {{ animation: pan576 11s linear infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .orbit-cw, .orbit-ccw, .px-l1, .px-l2, .px-l3, .px-l4 {{ animation: none; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#mh-clip)">
    <!-- Primary Paper Canvas -->
    <rect width="{w}" height="{h}" fill="{t['paper']}"/>
    <!-- Top Architectural Strip -->
    <rect x="0" y="0" width="{w}" height="{top_h}" fill="{t['paper_alt']}"/>
    <line x1="0" y1="{top_h}" x2="{w}" y2="{top_h}" stroke="{t['rule']}" stroke-width="1"/>

    <!-- Autonomous 4-Layer Commit-Driven Isometric Parallax Sky -->
    <g clip-path="url(#mh-sky-clip)">
      <!-- Layer 1: Far Architectural Grid (56s) -->
      <g class="px-l1">{layer1}</g>

      <!-- Anchored Celestial Swiss Vermilion Disc & Orbiting Rings -->
      <g>
        <circle cx="472" cy="110" r="46" fill="{crimson['bg']}"/>
        <g class="orbit-cw">
          <circle cx="472" cy="110" r="61" fill="none" stroke="{t['rule']}" stroke-width="1" stroke-dasharray="4 6" opacity="0.65"/>
          <circle cx="472" cy="49" r="3.5" fill="{t['ink']}"/>
        </g>
        <g class="orbit-ccw">
          <circle cx="472" cy="110" r="28" fill="none" stroke="{crimson['fg']}" stroke-width="1.2" stroke-dasharray="15 9"/>
          <rect x="469.5" y="107.5" width="5" height="5" fill="{crimson['fg']}"/>
        </g>
      </g>

      <!-- Layer 2: Real 16-Week Commit-Driven Isometric Skyline (32s) -->
      <g class="px-l2">{layer2}</g>

      <!-- Layer 3: Mid-Near Spatial Wireframes & Plinths (19s) -->
      <g class="px-l3">{layer3}</g>

      <!-- Layer 4: Fast Foreground Horizon Survey Rail (11s) -->
      <g class="px-l4">{layer4}</g>
    </g>

    <!-- Crisp Clean Statement Footer Zone Below Horizon -->
    <rect x="0" y="{horizon_y:.1f}" width="{split_x}" height="{h - horizon_y:.1f}" fill="{t['paper']}"/>
    <line x1="0" y1="{horizon_y:.1f}" x2="{split_x}" y2="{horizon_y:.1f}" stroke="{t['rule']}" stroke-width="1"/>

    <!-- Right Discipline Stack -->
    {''.join(right_rows)}
    <line x1="{split_x}" y1="{top_h}" x2="{split_x}" y2="{h}" stroke="{t['rule']}" stroke-width="1.2"/>
  </g>

  <!-- Top Bar Typography -->
  <text x="20" y="21.5" font-family="{FONT_MONO}" font-size="11" font-weight="600" fill="{t['ink']}">{esc(config['username'])} / {esc(config['edition_label'])}</text>
  <text x="{w - 20}" y="21.5" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{t['ink_sub']}">{metrics['total_contributions']:,} yearly contributions</text>

  <!-- Main Swiss Display Name (Crisp Front Layer) -->
  <text x="32" y="98" font-family="{FONT_SANS}" font-size="52" font-weight="800" letter-spacing="-1.8" fill="{t['ink']}">{esc(config['headline_lines'][0])}</text>
  <text x="32" y="150" font-family="{FONT_SANS}" font-size="52" font-weight="800" letter-spacing="-1.8" fill="{t['ink']}">{esc(config['headline_lines'][1])}</text>

  <!-- Editorial Statement -->
  {stmt_svg}

  <!-- Crisp Outer Frame -->
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2" fill="none" stroke="{t['rule']}" stroke-width="1.5"/>
</svg>
"""


def link_glyph(link_id: str, color: str) -> str:
    if link_id == "portfolio":
        return (
            f'<g transform="translate(11,13)" stroke="{color}" stroke-width="1.6" fill="none" stroke-linecap="square">'
            f'<polygon points="9,1.5 16.5,5.5 16.5,12.5 9,16.5 1.5,12.5 1.5,5.5"/>'
            f'<polyline points="1.5,5.5 9,9.5 16.5,5.5"/>'
            f'<line x1="9" y1="9.5" x2="9" y2="16.5"/>'
            f"</g>"
        )
    if link_id == "email":
        return (
            f'<g transform="translate(11,13)" stroke="{color}" stroke-width="1.6" fill="none" stroke-linecap="square">'
            f'<rect x="1" y="3" width="16" height="12"/>'
            f'<polyline points="1.5,4 9,10 16.5,4"/>'
            f"</g>"
        )
    if link_id == "itch":
        return (
            f'<g transform="translate(11,13)" stroke="{color}" stroke-width="1.6" fill="none" stroke-linecap="square">'
            f'<rect x="1" y="4" width="16" height="10" rx="2"/>'
            f'<line x1="5.5" y1="7" x2="5.5" y2="11"/><line x1="3.5" y1="9" x2="7.5" y2="9"/>'
            f'<circle cx="12.5" cy="8.2" r="1" fill="{color}" stroke="none"/>'
            f'<circle cx="14.5" cy="10.2" r="1" fill="{color}" stroke="none"/>'
            f"</g>"
        )
    return (
        f'<g transform="translate(11,13)" stroke="{color}" stroke-width="1.8" fill="none" stroke-linecap="square">'
        f'<line x1="4" y1="2.5" x2="4" y2="15.5"/>'
        f'<polyline points="13.5,3 5.5,9 14,15.5"/>'
        f"</g>"
    )


def render_connect_button(link: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    acc = t["accents"][link["accent"]]
    surf = link.get("surface", "paper")
    if surf == "crimson":
        bg = acc["bg"]
        fg = acc["fg"]
        sub = acc["sub"]
        icon_bg = t["invert_bg"]
        icon_fg = t["invert_fg"]
        border = t["rule"]
    elif surf == "invert":
        bg = t["invert_bg"]
        fg = t["invert_fg"]
        sub = t["invert_sub"]
        icon_bg = acc["bg"]
        icon_fg = acc["fg"]
        border = t["rule"]
    elif surf == "paper_alt":
        bg = t["paper_alt"]
        fg = t["ink"]
        sub = t["ink_sub"]
        icon_bg = acc["bg"]
        icon_fg = acc["fg"]
        border = t["rule"]
    else:
        bg = t["paper"]
        fg = t["ink"]
        sub = t["ink_sub"]
        icon_bg = acc["bg"]
        icon_fg = acc["fg"]
        border = t["rule"]

    w, h = 212, 54
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(link['label'])}">
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2" fill="{bg}" stroke="{border}" stroke-width="1.5"/>
  <rect x="1" y="1" width="40" height="{h - 2}" fill="{icon_bg}"/>
  <line x1="41" y1="1" x2="41" y2="{h - 1}" stroke="{border}" stroke-width="1"/>
  {link_glyph(link['id'], icon_fg)}
  <text x="52" y="23" font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="{fg}">{esc(link['label'])}</text>
  <text x="52" y="39.5" font-family="{FONT_MONO}" font-size="9.6" fill="{sub}">{esc(link['sub'])}</text>
  <text x="{w - 11}" y="30.5" text-anchor="end" font-family="{FONT_SANS}" font-size="13.5" font-weight="700" fill="{fg}">&#8599;</text>
</svg>
"""


def project_wide_pane(
    art: str,
    pane_x: float,
    pane_w: float,
    h: float,
    primary: str,
    secondary: str,
    pane_bg: str,
    rule_inner: str,
    muted: str,
    fg_on_primary: str,
) -> str:
    if art == "waveform":
        # Mathematically locked keystroke waveform: smooth cubic spline + exact baseline stems
        raw_pts = [
            (0, 146), (16, 130), (32, 136), (48, 102), (64, 122),
            (80, 86), (96, 114), (112, 132), (128, 104), (144, 136),
        ]
        x0 = pane_x + 16
        pts = [(x0 + dx, y) for dx, y in raw_pts]
        peaks = {3, 5, 8}

        curve_d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            mx = (x1 + x2) / 2
            curve_d += f" C {mx:.1f} {y1:.1f}, {mx:.1f} {y2:.1f}, {x2:.1f} {y2:.1f}"
        area_d = f"{curve_d} L {pts[-1][0]:.1f} 162 L {pts[0][0]:.1f} 162 Z"

        stems_svg = "".join(
            f'<line x1="{x:.1f}" y1="162" x2="{x:.1f}" y2="{y:.1f}" '
            f'stroke="{primary if i in peaks else secondary}" '
            f'stroke-opacity="{0.65 if i in peaks else 0.22}" '
            f'stroke-width="{1.7 if i in peaks else 1.1}"/>'
            for i, (x, y) in enumerate(pts)
        )
        nodes_svg = "".join(
            (
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.6" fill="{primary}" fill-opacity="0.22"/>'
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="{primary}"/>'
            )
            if i in peaks
            else f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.6" fill="{secondary}" fill-opacity="0.48"/>'
            for i, (x, y) in enumerate(pts)
        )
        return (
            f'<g>'
            f'<defs><linearGradient id="pw-fill-{int(pane_x)}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{primary}" stop-opacity="0.28"/>'
            f'<stop offset="100%" stop-color="{primary}" stop-opacity="0"/>'
            f'</linearGradient></defs>'
            f'<rect x="{pane_x}" y="1" width="{pane_w - 1}" height="{h - 2}" fill="{pane_bg}"/>'
            f'<line x1="{pane_x}" y1="1" x2="{pane_x}" y2="{h - 1}" stroke="{rule_inner}" stroke-width="1"/>'
            f'<text x="{pane_x + 14}" y="26" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{muted}">SIGNAL / DP</text>'
            f'<text x="{pane_x + pane_w - 14}" y="26" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{muted}">LSTM</text>'
            f'<line x1="{pane_x + 14}" y1="88" x2="{pane_x + pane_w - 14}" y2="88" stroke="{secondary}" stroke-opacity="0.1" stroke-dasharray="2 4"/>'
            f'<line x1="{pane_x + 14}" y1="125" x2="{pane_x + pane_w - 14}" y2="125" stroke="{secondary}" stroke-opacity="0.1" stroke-dasharray="2 4"/>'
            f'<line x1="{pane_x + 14}" y1="162" x2="{pane_x + pane_w - 14}" y2="162" stroke="{secondary}" stroke-opacity="0.32" stroke-width="1"/>'
            f'<path d="{area_d}" fill="url(#pw-fill-{int(pane_x)})"/>'
            f'{stems_svg}'
            f'<path d="{curve_d}" fill="none" stroke="{primary}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'
            f'{nodes_svg}'
            f'<text x="{pane_x + 14}" y="{h - 18}" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{muted}">FL + DP</text>'
            f'<text x="{pane_x + pane_w - 14}" y="{h - 18}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{muted}">MIA EVAL</text>'
            f"</g>"
        )

    # mesh: 4 clean non-overlapping rounded orthogonal routes meeting at central hub (cx, cy)
    cx = pane_x + pane_w / 2
    cy = 104.0
    lx = pane_x + 12
    rx = pane_x + pane_w - 70
    bw = 58.0
    left_edge = lx + bw
    right_edge = rx
    return (
        f'<g>'
        f'<rect x="{pane_x}" y="1" width="{pane_w - 1}" height="{h - 2}" fill="{pane_bg}"/>'
        f'<line x1="{pane_x}" y1="1" x2="{pane_x}" y2="{h - 1}" stroke="{rule_inner}" stroke-width="1"/>'
        f'<text x="{pane_x + 14}" y="26" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{muted}">TOPOLOGY</text>'
        f'<text x="{pane_x + pane_w - 14}" y="26" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{muted}">DOCKER</text>'
        # Top-left & top-right jade routes into hub
        f'<path d="M {left_edge:.1f} 75 H {cx - 5:.1f} Q {cx:.1f} 75 {cx:.1f} 80 V {cy - 5:.1f}" fill="none" stroke="{primary}" stroke-width="1.5" stroke-linecap="round"/>'
        f'<path d="M {right_edge:.1f} 75 H {cx + 5:.1f} Q {cx:.1f} 75 {cx:.1f} 80 V {cy - 5:.1f}" fill="none" stroke="{primary}" stroke-width="1.5" stroke-linecap="round"/>'
        # Bottom-left & bottom-right ink routes into hub
        f'<path d="M {left_edge:.1f} 133 H {cx - 5:.1f} Q {cx:.1f} 133 {cx:.1f} 128 V {cy + 5:.1f}" fill="none" stroke="{secondary}" stroke-opacity="0.45" stroke-width="1.35" stroke-linecap="round"/>'
        f'<path d="M {right_edge:.1f} 133 H {cx + 5:.1f} Q {cx:.1f} 133 {cx:.1f} 128 V {cy + 5:.1f}" fill="none" stroke="{secondary}" stroke-opacity="0.45" stroke-width="1.35" stroke-linecap="round"/>'
        # Central hub junction + edge port dots
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.8" fill="{primary}"/>'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="1.9" fill="{pane_bg}"/>'
        f'<circle cx="{left_edge:.1f}" cy="75" r="2.1" fill="{primary}"/>'
        f'<circle cx="{right_edge:.1f}" cy="75" r="2.1" fill="{primary}"/>'
        f'<circle cx="{left_edge:.1f}" cy="133" r="1.9" fill="{secondary}" fill-opacity="0.55"/>'
        f'<circle cx="{right_edge:.1f}" cy="133" r="1.9" fill="{secondary}" fill-opacity="0.55"/>'
        # 4 crisp service boxes
        f'<rect x="{lx:.1f}" y="62" width="{bw:.1f}" height="26" rx="1.5" fill="{primary}"/>'
        f'<text x="{lx + bw / 2:.1f}" y="78.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{fg_on_primary}">WS GATE</text>'
        f'<rect x="{rx:.1f}" y="62" width="{bw:.1f}" height="26" rx="1.5" fill="{secondary}" fill-opacity="0.08" stroke="{secondary}" stroke-opacity="0.7" stroke-width="1.1"/>'
        f'<text x="{rx + bw / 2:.1f}" y="78.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{secondary}">ARENA JS</text>'
        f'<rect x="{lx:.1f}" y="120" width="{bw:.1f}" height="26" rx="1.5" fill="{secondary}" fill-opacity="0.08" stroke="{secondary}" stroke-opacity="0.7" stroke-width="1.1"/>'
        f'<text x="{lx + bw / 2:.1f}" y="136.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{secondary}">JAVA SVC</text>'
        f'<rect x="{rx:.1f}" y="120" width="{bw:.1f}" height="26" rx="1.5" fill="none" stroke="{primary}" stroke-width="1.35"/>'
        f'<text x="{rx + bw / 2:.1f}" y="136.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.8" font-weight="700" fill="{primary}">STATE</text>'
        f'<text x="{pane_x + 14}" y="{h - 18}" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{muted}">POLYGLOT</text>'
        f'<text x="{pane_x + pane_w - 14}" y="{h - 18}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{muted}">REALTIME</text>'
        f"</g>"
    )


def project_compact_corner(art: str, w: float, color: str, bg: str) -> str:
    # Rich, prominent right-hand editorial illustration column (x: 204..314, y: 18..156)
    div_line = f'<line x1="202" y1="20" x2="202" y2="156" stroke="{color}" stroke-opacity="0.22" stroke-width="1"/>'
    if art == "prism":
        return (
            f'<g>'
            f'{div_line}'
            f'<g transform="translate(208, 22)">'
            # Scan base ellipse & Z-axis laser
            f'<ellipse cx="52" cy="112" rx="42" ry="12" fill="{color}" fill-opacity="0.08" stroke="{color}" stroke-opacity="0.34" stroke-width="1" stroke-dasharray="3 3"/>'
            f'<line x1="52" y1="6" x2="52" y2="122" stroke="{color}" stroke-opacity="0.4" stroke-width="1" stroke-dasharray="2 3"/>'
            # Outer exploded spatial wireframe volume
            f'<polygon points="52,12 92,33 92,82 52,103 12,82 12,33" fill="{color}" fill-opacity="0.06" stroke="{color}" stroke-opacity="0.52" stroke-width="1.15" stroke-linejoin="round"/>'
            f'<polyline points="12,33 52,54 92,33" fill="none" stroke="{color}" stroke-opacity="0.35" stroke-width="1"/>'
            # Exploded axial dissection slices L3, L2, L1
            f'<polygon points="52,66 80,80 52,94 24,80" fill="{color}" fill-opacity="0.14" stroke="{color}" stroke-opacity="0.6" stroke-width="1.05" stroke-linejoin="round"/>'
            f'<polygon points="52,44 82,59 52,74 22,59" fill="{color}" fill-opacity="0.26" stroke="{color}" stroke-opacity="0.92" stroke-width="1.3" stroke-linejoin="round"/>'
            f'<polygon points="52,51 66,58 52,65 38,58" fill="{color}" fill-opacity="0.28" stroke="{color}" stroke-opacity="0.9" stroke-width="0.9" stroke-dasharray="2 2"/>'
            f'<polygon points="52,22 78,35 52,48 26,35" fill="{color}" fill-opacity="0.18" stroke="{color}" stroke-opacity="0.72" stroke-width="1.1" stroke-linejoin="round"/>'
            # Axis nodes & layer labels
            f'<circle cx="52" cy="35" r="2.1" fill="{color}"/>'
            f'<circle cx="52" cy="59" r="2.6" fill="{color}"/>'
            f'<circle cx="52" cy="80" r="2.1" fill="{color}"/>'
            f'<line x1="82" y1="59" x2="96" y2="59" stroke="{color}" stroke-opacity="0.68" stroke-width="1"/>'
            f'<text x="98" y="62" font-family="{FONT_MONO}" font-size="7.8" font-weight="700" fill="{color}" fill-opacity="0.88">L2</text>'
            f'<line x1="78" y1="35" x2="96" y2="35" stroke="{color}" stroke-opacity="0.45" stroke-width="1"/>'
            f'<text x="98" y="38" font-family="{FONT_MONO}" font-size="7.8" font-weight="600" fill="{color}" fill-opacity="0.68">L1</text>'
            f'</g></g>'
        )

    # pond: rich 2D shrimp-farming basin with HLSL water ripple lines + O2/LV resource gauges
    depth_map = [
        [0.12, 0.22, 0.34, 0.26, 0.14],
        [0.20, 0.42, 0.62, 0.48, 0.22],
        [0.18, 0.38, 0.56, 0.68, 0.30],
        [0.12, 0.24, 0.32, 0.26, 0.14],
    ]
    cells_svg = "".join(
        f'<rect x="{8 + c * 18.5:.1f}" y="{10 + r * 17.5:.1f}" width="15.5" height="14.5" rx="1.5" fill="{color}" fill-opacity="{op}"/>'
        for r, row in enumerate(depth_map)
        for c, op in enumerate(row)
    )
    return (
        f'<g>'
        f'{div_line}'
        f'<g transform="translate(210, 22)">'
        f'<rect x="2" y="4" width="102" height="80" rx="2" fill="{color}" fill-opacity="0.06" stroke="{color}" stroke-opacity="0.4" stroke-width="1.15"/>'
        f'{cells_svg}'
        f'<path d="M 10 38 Q 30 31, 50 38 T 96 38" fill="none" stroke="{bg}" stroke-opacity="0.9" stroke-width="1.5" stroke-linecap="round"/>'
        f'<path d="M 14 59 Q 36 52, 58 59 T 94 59" fill="none" stroke="{bg}" stroke-opacity="0.74" stroke-width="1.35" stroke-linecap="round"/>'
        f'<circle cx="52" cy="36" r="3" fill="{bg}"/>'
        f'<circle cx="71" cy="54" r="2.6" fill="{bg}"/>'
        f'<circle cx="32" cy="53" r="2" fill="{bg}" fill-opacity="0.85"/>'
        f'<text x="4" y="99" font-family="{FONT_MONO}" font-size="7.6" font-weight="700" fill="{color}" fill-opacity="0.78">O2</text>'
        f'<rect x="19" y="93" width="38" height="5" rx="1" fill="{color}" fill-opacity="0.18"/>'
        f'<rect x="19" y="93" width="30" height="5" rx="1" fill="{color}" fill-opacity="0.78"/>'
        f'<text x="64" y="99" font-family="{FONT_MONO}" font-size="7.6" font-weight="700" fill="{color}" fill-opacity="0.78">LV</text>'
        f'<rect x="79" y="93" width="24" height="5" rx="1" fill="{color}" fill-opacity="0.18"/>'
        f'<rect x="79" y="93" width="17" height="5" rx="1" fill="{color}" fill-opacity="0.78"/>'
        f'<text x="4" y="116" font-family="{FONT_MONO}" font-size="7.6" font-weight="600" fill="{color}" fill-opacity="0.68">POND SIM / HLSL</text>'
        f'</g></g>'
    )


def render_project_card(proj: dict[str, Any], metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    is_wide = proj["layout"] == "wide"
    w = 536 if is_wide else 328
    h = 224
    stars = metrics["repo_stars"].get(proj["repo"], 0)
    theme_key = proj["theme"]

    if theme_key == "invert":
        bg = t["invert_bg"]
        fg = t["invert_fg"]
        sub = t["invert_sub"]
        muted = t["invert_muted"]
        rule_inner = t["invert_rule"]
        pane_bg = "#1D1C19" if mode == "light" else "#E9E5DC"
        tag_bg = "none"
        tag_border = t["invert_rule"]
        tag_fg = t["invert_sub"]
        art_primary = t["accents"][proj["accent"]]["bg"]
        art_fg_on_primary = t["accents"][proj["accent"]]["fg"]
        art_secondary = t["invert_fg"]
        cta_color = t["accents"][proj["accent"]]["ink"]
    elif theme_key in ("cobalt", "ochre", "crimson", "jade"):
        acc = t["accents"][theme_key]
        bg = acc["bg"]
        fg = acc["fg"]
        sub = acc["sub"]
        muted = acc["sub"]
        rule_inner = acc["fg"]
        pane_bg = acc["bg"]
        tag_bg = "none"
        tag_border = acc["fg"]
        tag_fg = acc["fg"]
        art_primary = acc["fg"]
        art_fg_on_primary = acc["bg"]
        art_secondary = acc["fg"]
        cta_color = acc["fg"]
    else:
        bg = t["paper"]
        fg = t["ink"]
        sub = t["ink_sub"]
        muted = t["ink_muted"]
        rule_inner = t["rule_soft"]
        pane_bg = t["paper_alt"]
        tag_bg = t["paper_alt"]
        tag_border = t["rule_soft"]
        tag_fg = t["ink"]
        art_primary = t["accents"][proj["accent"]]["bg"]
        art_fg_on_primary = t["accents"][proj["accent"]]["fg"]
        art_secondary = t["ink"]
        cta_color = t["accents"][proj["accent"]]["ink"]

    rule_opacity = "0.28" if theme_key in ("cobalt", "ochre", "crimson", "jade") else "1"
    content_right = 356 if is_wide else w

    if is_wide:
        visual_svg = project_wide_pane(
            proj["art"],
            pane_x=360,
            pane_w=w - 360,
            h=h,
            primary=art_primary,
            secondary=art_secondary,
            pane_bg=pane_bg,
            rule_inner=rule_inner,
            muted=muted,
            fg_on_primary=art_fg_on_primary,
        )
        title_block = f'<text x="22" y="56" font-family="{FONT_SANS}" font-size="18.5" font-weight="800" letter-spacing="-0.4" fill="{fg}">{esc(proj["title"])}</text>'
        desc_y0 = 84
    else:
        visual_svg = project_compact_corner(proj["art"], w=w, color=art_primary, bg=bg)
        title_block = (
            f'<text x="20" y="54" font-family="{FONT_SANS}" font-size="20" font-weight="800" letter-spacing="-0.5" fill="{fg}">{esc(proj["title"])}</text>'
            f'<text x="20" y="72" font-family="{FONT_SANS}" font-size="12" font-weight="600" fill="{sub}">{esc(proj.get("subtitle", ""))}</text>'
        )
        desc_y0 = 96

    desc_x = 22 if is_wide else 20
    lines_svg = "".join(
        f'<text x="{desc_x}" y="{desc_y0 + i * 18}" font-family="{FONT_SANS}" font-size="11.8" fill="{sub}">{esc(line)}</text>'
        for i, line in enumerate(proj["lines"])
    )

    tag_svgs: list[str] = []
    tx = 22.0
    ty = 180.0
    cta_reserve = 78.0 if is_wide else 74.0
    max_tx = content_right - cta_reserve
    for tag in proj["tags"]:
        tw = approx_w(tag, 9.6, mono=True) + 12
        if tx + tw > max_tx:
            break
        tag_svgs.append(
            f'<g transform="translate({tx:.1f},{ty:.1f})">'
            f'<rect width="{tw:.1f}" height="22" rx="1" fill="{tag_bg}" stroke="{tag_border}" stroke-opacity="{rule_opacity}" stroke-width="1"/>'
            f'<text x="{tw / 2:.1f}" y="14.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.6" font-weight="600" fill="{tag_fg}">{esc(tag)}</text>'
            f"</g>"
        )
        tx += tw + 5

    if proj["url"].startswith("https://github.com"):
        cta_label = f"Star {stars}" if stars > 0 else "Repo"
    elif proj["url"]:
        cta_label = "itch.io"
    else:
        cta_label = "Archive"

    top_meta = f"{proj['repo']} / {proj['status']}" if is_wide else proj["status"]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(proj['title'])}">
  <defs>
    <clipPath id="pc-{esc(proj['id'])}">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2"/>
    </clipPath>
  </defs>
  <g clip-path="url(#pc-{esc(proj['id'])})">
    <rect width="{w}" height="{h}" fill="{bg}"/>
    {visual_svg}

    <text x="22" y="28" font-family="{FONT_MONO}" font-size="10.2" font-weight="600" fill="{muted}">{esc(top_meta)}</text>
    {title_block}
    {lines_svg}

    <line x1="22" y1="168" x2="{content_right - 16}" y2="168" stroke="{rule_inner}" stroke-opacity="{rule_opacity}" stroke-width="1"/>
    {''.join(tag_svgs)}
    <text x="{content_right - 16}" y="195" text-anchor="end" font-family="{FONT_MONO}" font-size="10.8" font-weight="700" fill="{cta_color}">{esc(cta_label)}</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2" fill="none" stroke="{t['rule']}" stroke-width="1.5"/>
</svg>
"""


def render_org_card(org: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    w, h = 880, 216
    split_x = 536
    acc = t["accents"][org["accent"]]

    lines_svg = "".join(
        f'<text x="24" y="{101 + i * 18}" font-family="{FONT_SANS}" font-size="11.8" fill="{t["ink_sub"]}">{esc(line)}</text>'
        for i, line in enumerate(org["lines"])
    )

    tag_svgs: list[str] = []
    tx = 24.0
    ty = 172.0
    max_tx = 516.0 - 78.0
    for tag in org["tags"]:
        tw = approx_w(tag, 9.4, mono=True) + 12
        if tx + tw > max_tx:
            break
        tag_svgs.append(
            f'<g transform="translate({tx:.1f},{ty:.1f})">'
            f'<rect width="{tw:.1f}" height="22" rx="1" fill="{t["paper_alt"]}" stroke="{t["rule_soft"]}" stroke-width="1"/>'
            f'<text x="{tw / 2:.1f}" y="14.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.4" font-weight="600" fill="{t["ink_sub"]}">{esc(tag)}</text>'
            f"</g>"
        )
        tx += tw + 5

    domain_svgs: list[str] = []
    for i, dom in enumerate(org["domains"]):
        col = i % 2
        row = i // 2
        cx = 554 + col * 160
        cy = 44 + row * 46
        dom_acc = t["accents"][dom["accent"]]
        domain_svgs.append(
            f"<g>"
            f'<rect x="{cx}" y="{cy}" width="148" height="36" rx="1" fill="{t["paper"]}" stroke="{t["rule_soft"]}" stroke-width="1"/>'
            f'<rect x="{cx + 10}" y="{cy + 15}" width="6" height="6" fill="{dom_acc["bg"]}"/>'
            f'<text x="{cx + 22}" y="{cy + 21.5}" font-family="{FONT_MONO}" font-size="9.2" font-weight="600" fill="{t["ink"]}">{esc(dom["label"])}</text>'
            f"</g>"
        )

    top_meta = f"{org['org']} / {org['status']}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(org['title'])}">
  <defs>
    <clipPath id="org-{esc(org['id'])}">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2"/>
    </clipPath>
  </defs>
  <g clip-path="url(#org-{esc(org['id'])})">
    <rect width="{w}" height="{h}" fill="{t['paper']}"/>
    <rect x="{split_x}" y="0" width="{w - split_x}" height="{h}" fill="{t['paper_alt']}"/>
    <line x1="{split_x}" y1="0" x2="{split_x}" y2="{h}" stroke="{t['rule_soft']}" stroke-width="1"/>

    <text x="24" y="28" font-family="{FONT_MONO}" font-size="10.2" font-weight="600" fill="{t['ink_muted']}">{esc(top_meta)}</text>
    <text x="24" y="56" font-family="{FONT_SANS}" font-size="21" font-weight="800" letter-spacing="-0.5" fill="{t['ink']}">{esc(org['title'])}</text>
    <text x="24" y="75" font-family="{FONT_MONO}" font-size="10.6" font-weight="600" fill="{acc['ink']}">{esc(org['subtitle'])}</text>
    {lines_svg}

    <line x1="24" y1="158" x2="516" y2="158" stroke="{t['rule_soft']}" stroke-width="1"/>
    {''.join(tag_svgs)}
    <text x="516" y="187" text-anchor="end" font-family="{FONT_MONO}" font-size="10.8" font-weight="700" fill="{acc['ink']}">Catalog</text>

    <text x="554" y="24" font-family="{FONT_MONO}" font-size="9.0" font-weight="700" fill="{t['ink_muted']}">SYSTEMS MATRIX</text>
    <text x="862" y="24" text-anchor="end" font-family="{FONT_MONO}" font-size="9.0" font-weight="700" fill="{t['ink_muted']}">40 PROJECTS</text>
    {''.join(domain_svgs)}
    <text x="554" y="198" font-family="{FONT_MONO}" font-size="9.0" font-weight="700" fill="{t['ink_muted']}">9 LANGUAGES</text>
    <text x="862" y="198" text-anchor="end" font-family="{FONT_MONO}" font-size="9.0" font-weight="700" fill="{t['ink_muted']}">CI + SLSA</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2" fill="none" stroke="{t['rule']}" stroke-width="1.5"/>
</svg>
"""


def render_tech_stack(config: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    w, h = 880, 240
    split_x = 524
    row_h = h / 4  # 60.0

    rows_svg: list[str] = []
    for idx, grp in enumerate(config["tech_stack"]):
        ry = idx * row_h
        acc = t["accents"][grp["accent"]]
        line = f'<line x1="0" y1="{ry:.1f}" x2="{split_x}" y2="{ry:.1f}" stroke="{t["rule_soft"]}" stroke-width="1"/>' if idx > 0 else ""
        items_str = ", ".join(grp["items"])
        rows_svg.append(
            f"<g>"
            f"{line}"
            f'<rect x="20" y="{ry + 16:.1f}" width="9" height="9" fill="{acc["bg"]}"/>'
            f'<text x="38" y="{ry + 25:.1f}" font-family="{FONT_SANS}" font-size="13.5" font-weight="700" fill="{t["ink"]}">{esc(grp["category"])}</text>'
            f'<text x="{split_x - 20}" y="{ry + 24:.1f}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t["ink_muted"]}">0{idx + 1}</text>'
            f'<text x="38" y="{ry + 45:.1f}" font-family="{FONT_MONO}" font-size="10.0" fill="{t["ink_sub"]}">{esc(items_str)}</text>'
            f"</g>"
        )

    # Right tactile rotated sticker collage (inspired by UIlora uilora-tags-bento + print offset)
    stickers_svg: list[str] = []
    for st in config["sticker_highlights"]:
        accent_key = st["accent"]
        if accent_key == "invert":
            sbg, sfg = t["invert_bg"], t["invert_fg"]
        elif accent_key == "paper":
            sbg, sfg = t["paper"], t["ink"]
        else:
            sbg, sfg = t["accents"][accent_key]["bg"], t["accents"][accent_key]["fg"]

        sw = approx_w(st["label"], 11.5, mono=False) + 22
        sh = 28
        sx = split_x + st["x"]
        sy = st["y"]
        rot = st["rotate"]
        cx = sx + sw / 2
        cy = sy + sh / 2
        stickers_svg.append(
            f'<g transform="rotate({rot} {cx:.1f} {cy:.1f})">'
            f'<rect x="{sx + 2.5:.1f}" y="{sy + 2.5:.1f}" width="{sw:.1f}" height="{sh}" rx="2" fill="{t["rule"]}" opacity="0.28"/>'
            f'<rect x="{sx:.1f}" y="{sy:.1f}" width="{sw:.1f}" height="{sh}" rx="2" fill="{sbg}" stroke="{t["rule"]}" stroke-width="1.2"/>'
            f'<text x="{cx:.1f}" y="{sy + 18:.1f}" text-anchor="middle" font-family="{FONT_SANS}" font-size="11.5" font-weight="700" fill="{sfg}">{esc(st["label"])}</text>'
            f"</g>"
        )

    total_tools = sum(len(grp["items"]) for grp in config["tech_stack"])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Tech Stack and Core Tools">
  <defs>
    <clipPath id="stk-clip">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2"/>
    </clipPath>
    <pattern id="stk-dots" width="16" height="16" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.9" fill="{t['ink_muted']}" opacity="0.35"/>
    </pattern>
  </defs>

  <g clip-path="url(#stk-clip)">
    <rect x="0" y="0" width="{split_x}" height="{h}" fill="{t['paper']}"/>
    <rect x="{split_x}" y="0" width="{w - split_x}" height="{h}" fill="{t['paper_alt']}"/>
    <rect x="{split_x}" y="0" width="{w - split_x}" height="{h}" fill="url(#stk-dots)"/>

    {''.join(rows_svg)}

    <line x1="{split_x}" y1="0" x2="{split_x}" y2="{h}" stroke="{t['rule']}" stroke-width="1.2"/>
    <text x="{split_x + 20}" y="24" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" fill="{t['ink_muted']}">Core tools</text>
    {''.join(stickers_svg)}
    <text x="{w - 18}" y="{h - 14}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{t['ink_muted']}">{len(config['tech_stack'])} disciplines, {total_tools} tools</text>
  </g>

  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2" fill="none" stroke="{t['rule']}" stroke-width="1.5"/>
</svg>
"""


def render_analytics(metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    w, h = 880, 336
    split_x = 516
    top_h = 36
    crimson = t["accents"]["crimson"]["ink"]

    # 2x2 Swiss KPI Cross-Ledger (ZERO nested rounded boxes, clean breathing room!)
    kpi_h = 148
    kpi_mid_x = split_x / 2  # 258
    kpi_mid_y = top_h + kpi_h / 2  # 110
    kpis = [
        (22, top_h + 12, "Yearly contributions", f"{metrics['total_contributions']:,}", "last 12 months", crimson),
        (kpi_mid_x + 22, top_h + 12, "Streak (current / best)", f"{metrics['current_streak']}d / {metrics['longest_streak']}d", "active cadence", t["ink"]),
        (22, kpi_mid_y + 12, "Pull requests", f"{metrics['total_prs']:,}", f"{metrics['total_commits']:,} total commits", t["ink"]),
        (kpi_mid_x + 22, kpi_mid_y + 12, "Original repositories", f"{metrics['repo_count']}", f"{metrics['total_stars']} stars, {metrics['followers']} followers", t["ink"]),
    ]
    kpi_svgs = "".join(
        f'<g>'
        f'<text x="{kx:.1f}" y="{ky + 11:.1f}" font-family="{FONT_SANS}" font-size="11" font-weight="600" fill="{t["ink_sub"]}">{esc(lbl)}</text>'
        f'<text x="{kx:.1f}" y="{ky + 37:.1f}" font-family="{FONT_MONO}" font-size="23" font-weight="700" letter-spacing="-0.6" fill="{color}">{esc(val)}</text>'
        f'<text x="{kx:.1f}" y="{ky + 52:.1f}" font-family="{FONT_MONO}" font-size="10" fill="{t["ink_muted"]}">{esc(sub)}</text>'
        f"</g>"
        for kx, ky, lbl, val, sub, color in kpis
    )

    # 16-week Crisp Solid Bars (NO per-bar gradient! Single solid Vermilion highlight on peak!)
    weekly = metrics["weekly_16"] or [0] * 16
    peak = max(max(weekly), 1)
    peak_idx = weekly.index(max(weekly))
    chart_top = top_h + kpi_h  # 164
    bar_base_y = h - 22  # 292
    bar_max_h = 74.0
    bar_x0 = 22.0
    bar_area_w = split_x - 44.0  # 472
    n_bars = len(weekly)
    bar_gap = 7.0
    bar_w = (bar_area_w - bar_gap * (n_bars - 1)) / max(n_bars, 1)

    bars_svg: list[str] = []
    sqrt_peak = math.sqrt(peak)
    for i, val in enumerate(weekly):
        bx = bar_x0 + i * (bar_w + bar_gap)
        if val == 0:
            bh = 3.0
            fill = t["bar_zero"]
        else:
            bh = max(7.0, (math.sqrt(val) / sqrt_peak) * bar_max_h)
            fill = t["bar_peak"] if i == peak_idx else t["bar_normal"]
        by = bar_base_y - bh
        bars_svg.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="1.5" fill="{fill}"/>'
        )
        if i == peak_idx and val > 0:
            bars_svg.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{by - 6:.1f}" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{t["bar_peak"]}">{val}</text>'
            )

    # Right Spread: Language Footprint Ledger (clean proportional tape + 2-column ruled ledger)
    langs = metrics["top_languages"]
    palette = t["lang_palette"]
    right_w = w - split_x  # 364
    tape_x = split_x + 22.0
    tape_y = top_h + 22.0
    tape_w = right_w - 44.0  # 320
    seg_gap = 2.0
    usable_w = tape_w - seg_gap * max(len(langs) - 1, 0)
    sx = tape_x
    tape_svgs: list[str] = []
    for item in langs:
        sw = max(4.0, (item["pct"] / 100.0) * usable_w)
        col_hex = palette.get(item["name"], t["ink_muted"])
        tape_svgs.append(f'<rect x="{sx:.1f}" y="{tape_y:.1f}" width="{sw:.1f}" height="12" fill="{col_hex}"/>')
        sx += sw + seg_gap

    ledger_svgs: list[str] = []
    col_w = 150
    for idx, item in enumerate(langs[:8]):
        col = idx % 2
        row = idx // 2
        lx = split_x + 22 + col * (col_w + 20)
        ly = top_h + 66 + row * 50
        col_hex = palette.get(item["name"], t["ink_muted"])
        rule_below = (
            f'<line x1="{lx}" y1="{ly + 24}" x2="{lx + col_w}" y2="{ly + 24}" stroke="{t["rule_soft"]}" stroke-width="1"/>'
            if row < 3
            else ""
        )
        ledger_svgs.append(
            f"<g>"
            f'<rect x="{lx}" y="{ly + 1}" width="10" height="10" fill="{col_hex}"/>'
            f'<text x="{lx + 18}" y="{ly + 10.5}" font-family="{FONT_SANS}" font-size="12.5" font-weight="700" fill="{t["ink"]}">{esc(item["name"])}</text>'
            f'<text x="{lx + col_w}" y="{ly + 10.5}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" fill="{t["ink_sub"]}">{item["pct"]:.1f}%</text>'
            f"{rule_below}"
            f"</g>"
        )

    scope_note = "Public & private repos live" if metrics["has_private_scope"] else "Public live + snapshot"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub Telemetry and Language Footprint">
  <defs>
    <clipPath id="an-clip">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2"/>
    </clipPath>
  </defs>

  <g clip-path="url(#an-clip)">
    <rect width="{w}" height="{h}" fill="{t['paper']}"/>
    <rect x="0" y="0" width="{w}" height="{top_h}" fill="{t['paper_alt']}"/>
    <line x1="0" y1="{top_h}" x2="{w}" y2="{top_h}" stroke="{t['rule']}" stroke-width="1"/>
    <line x1="{split_x}" y1="0" x2="{split_x}" y2="{h}" stroke="{t['rule']}" stroke-width="1.2"/>

    <!-- KPI Hairline Cross Rules -->
    <line x1="0" y1="{kpi_mid_y:.1f}" x2="{split_x}" y2="{kpi_mid_y:.1f}" stroke="{t['rule_soft']}" stroke-width="1"/>
    <line x1="{kpi_mid_x:.1f}" y1="{top_h}" x2="{kpi_mid_x:.1f}" y2="{chart_top}" stroke="{t['rule_soft']}" stroke-width="1"/>
    <line x1="0" y1="{chart_top}" x2="{split_x}" y2="{chart_top}" stroke="{t['rule_soft']}" stroke-width="1"/>

    {kpi_svgs}

    <!-- 16-Week Solid Bar Chart -->
    <text x="22" y="{chart_top + 22}" font-family="{FONT_SANS}" font-size="11.5" font-weight="700" fill="{t['ink']}">16-week contribution pulse</text>
    <text x="{split_x - 22}" y="{chart_top + 22}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{crimson}">Peak {peak} / wk</text>
    <line x1="22" y1="{bar_base_y - 38}" x2="{split_x - 22}" y2="{bar_base_y - 38}" stroke="{t['rule_soft']}" stroke-width="1" stroke-dasharray="3 4"/>
    <line x1="22" y1="{bar_base_y + 1}" x2="{split_x - 22}" y2="{bar_base_y + 1}" stroke="{t['rule']}" stroke-width="1"/>
    {''.join(bars_svg)}

    <!-- Right Language Ledger -->
    {''.join(tape_svgs)}
    {''.join(ledger_svgs)}
    <line x1="{split_x + 22}" y1="{h - 36}" x2="{w - 22}" y2="{h - 36}" stroke="{t['rule_soft']}" stroke-width="1"/>
    <text x="{split_x + 22}" y="{h - 15}" font-family="{FONT_MONO}" font-size="10.2" fill="{t['ink_muted']}">{esc(scope_note)}</text>
    <text x="{w - 22}" y="{h - 15}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.2" fill="{t['ink_muted']}">Daily 00:00 UTC</text>
  </g>

  <!-- Header Labels -->
  <text x="20" y="22.5" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="{t['ink']}">Activity</text>
  <text x="{split_x - 18}" y="22.5" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['ink_sub']}">Updated {esc(metrics['updated_date'])}</text>
  <text x="{split_x + 20}" y="22.5" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="{t['ink']}">Languages</text>
  <text x="{w - 18}" y="22.5" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['ink_sub']}">Top {len(langs)}</text>

  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2" fill="none" stroke="{t['rule']}" stroke-width="1.5"/>
</svg>
"""


def _flood_free_count(
    start: tuple[int, int],
    blocked: set[tuple[int, int]],
    valid: set[tuple[int, int]],
    cap: int = 16,
) -> int:
    """Count reachable unblocked cells from `start` up to `cap` to prevent corner traps."""
    seen: set[tuple[int, int]] = set(blocked)
    q: deque[tuple[int, int]] = deque()
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb = (start[0] + dx, start[1] + dy)
        if nb in valid and nb not in seen:
            seen.add(nb)
            q.append(nb)
    count = 0
    while q and count < cap:
        cx, cy = q.popleft()
        count += 1
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = (cx + dx, cy + dy)
            if nb in valid and nb not in seen:
                seen.add(nb)
                q.append(nb)
    return count


def _bfs_avoiding_body(
    head: tuple[int, int],
    target: tuple[int, int],
    body: list[tuple[int, int]],
    valid: set[tuple[int, int]],
) -> list[tuple[int, int]] | None:
    """
    Shortest simple orthogonal path from `head` to `target` that NEVER touches
    any currently occupied body cell (`set(body)`). Because the path is simple
    and disjoint from `body`, every 6-cell sliding window along `body + path`
    is guaranteed free of self-collisions and 180-degree U-turns.
    """
    blocked = set(body)
    q: deque[tuple[int, int]] = deque([head])
    parent: dict[tuple[int, int], tuple[int, int] | None] = {head: None}

    while q:
        cur = q.popleft()
        if cur == target:
            out: list[tuple[int, int]] = []
            node: tuple[int, int] | None = cur
            while node is not None and node != head:
                out.append(node)
                node = parent[node]
            out.reverse()
            return out

        cx, cy = cur
        # Prefer continuing smoothly along x/y directions
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            nb = (cx + dx, cy + dy)
            if nb in valid and nb not in blocked and nb not in parent:
                parent[nb] = cur
                q.append(nb)
    return None


def build_strict_grid_snake_path(
    grid_cells: list[dict[str, Any]],
    cols: int,
    snake_len: int = 6,
) -> tuple[list[tuple[int, int]], dict[tuple[int, int], int]]:
    """
    Computes a contiguous orthogonal track strictly inside the full `cols x 7`
    grid with ZERO self-collisions and ZERO 180-degree U-turns.
    Returns `(track, eaten_step)` where `track[:snake_len]` is the initial
    stretched body (tail -> head) and `eaten_step[pos]` is the move index `t >= 0`
    when the snake head enters `pos`.
    """
    valid: set[tuple[int, int]] = {(c, r) for c in range(cols) for r in range(7)}
    active: set[tuple[int, int]] = {(c["col"], c["row"]) for c in grid_cells if c["count"] > 0}

    # Start stretched cleanly along top-left row 0: tail (0,0) -> head (5,0)
    track: list[tuple[int, int]] = [(i, 0) for i in range(snake_len)]
    eaten_step: dict[tuple[int, int], int] = {}
    remaining = set(active)

    # Any active cell already covered by the initial head/body is cleared at step 0
    for pt in track:
        if pt in remaining:
            eaten_step[pt] = 0
            remaining.remove(pt)

    safety_iters = 0
    while remaining and safety_iters < 800:
        safety_iters += 1
        body = track[-snake_len:]
        head = body[-1]

        # Rank candidate targets by distance + gentle left-to-right sweep
        ordered_targets = sorted(
            remaining,
            key=lambda p: (abs(p[0] - head[0]) + abs(p[1] - head[1])) + 0.16 * max(0, p[0] - head[0]),
        )

        chosen_subpath: list[tuple[int, int]] | None = None
        for target in ordered_targets[:14]:
            sub = _bfs_avoiding_body(head, target, body, valid)
            if not sub:
                continue
            sim_body = (body + sub)[-snake_len:]
            # Verify the snake still has ample escape space after reaching `target`
            if _flood_free_count(sim_body[-1], set(sim_body), valid, cap=12) >= 6:
                chosen_subpath = sub
                break

        if chosen_subpath:
            for nxt in chosen_subpath:
                track.append(nxt)
                move_idx = len(track) - snake_len
                if nxt in remaining:
                    eaten_step[nxt] = move_idx
                    remaining.remove(nxt)
        else:
            # Escape move: step into the valid unblocked neighbor with maximum open space
            blocked = set(body)
            nbrs = [
                (head[0] + dx, head[1] + dy)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if (head[0] + dx, head[1] + dy) in valid and (head[0] + dx, head[1] + dy) not in blocked
            ]
            if not nbrs:
                break
            nearest = ordered_targets[0]
            nxt = max(
                nbrs,
                key=lambda p: (
                    _flood_free_count(p, set((body + [p])[-snake_len:]), valid, cap=16),
                    -(abs(p[0] - nearest[0]) + abs(p[1] - nearest[1])),
                ),
            )
            track.append(nxt)
            move_idx = len(track) - snake_len
            if nxt in remaining:
                eaten_step[nxt] = move_idx
                remaining.remove(nxt)

    # Hard mathematical invariants:
    # 1. Every coordinate strictly inside cols x 7 grid
    assert all(pt in valid for pt in track), "Strict-grid invariant violated!"
    # 2. Every consecutive step is a single orthogonal cell move
    for i in range(1, len(track)):
        assert abs(track[i][0] - track[i - 1][0]) + abs(track[i][1] - track[i - 1][1]) == 1, (
            f"Non-orthogonal jump at step {i}: {track[i-1]} -> {track[i]}"
        )
    # 3. Every `snake_len`-cell sliding window has all distinct cells (ZERO self-collision & ZERO U-turns)
    for i in range(len(track) - snake_len + 1):
        window = track[i : i + snake_len]
        assert len(set(window)) == snake_len, f"Self-collision or U-turn at step {i}: {window}"

    return track, eaten_step


def compress_waypoints(coords: list[tuple[float, float]]) -> list[tuple[int, float, float]]:
    """Keep only start, end, and direction-change corners for ultra-smooth compact CSS keyframes."""
    n = len(coords)
    if n <= 2:
        return [(i, coords[i][0], coords[i][1]) for i in range(n)]
    pts: list[tuple[int, float, float]] = [(0, coords[0][0], coords[0][1])]
    for i in range(1, n - 1):
        dx1 = coords[i][0] - coords[i - 1][0]
        dy1 = coords[i][1] - coords[i - 1][1]
        dx2 = coords[i + 1][0] - coords[i][0]
        dy2 = coords[i + 1][1] - coords[i][1]
        if (abs(dx1 - dx2) > 1e-4) or (abs(dy1 - dy2) > 1e-4):
            pts.append((i, coords[i][0], coords[i][1]))
    pts.append((n - 1, coords[-1][0], coords[-1][1]))
    return pts


def render_strict_snake(metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    w, h = 880, 224
    top_h = 36
    cell_size = 11.8
    cell_gap = 3.5
    step = cell_size + cell_gap  # 15.3
    cols = max(metrics["grid_weeks"], 53)
    grid_w = cols * step - cell_gap  # 807.4
    grid_h = 7 * step - cell_gap  # 103.6
    grid_x = (w - grid_w) / 2  # ~36.3
    grid_y = top_h + 22.0  # 58.0

    grid_cells = metrics["grid_cells"]
    cell_map: dict[tuple[int, int], int] = {(c["col"], c["row"]): c["count"] for c in grid_cells}
    max_cnt = max(metrics["max_day"], 1)
    snake_len = 6
    track, eaten_step = build_strict_grid_snake_path(grid_cells, cols=cols, snake_len=snake_len)

    # Number of discrete head moves (t = 0 .. num_moves - 1)
    num_moves = max(len(track) - snake_len + 1, 2)
    total_steps = max(num_moves + 4, 20)
    anim_dur = 24.0  # seconds per full loop

    def cell_xy(c: int, r: int) -> tuple[float, float]:
        return (grid_x + c * step, grid_y + r * step)

    def level_color(cnt: int) -> str:
        if cnt <= 0:
            return t["snake_empty"]
        ratio = cnt / max_cnt
        lvls = t["snake_levels"]
        if ratio <= 0.15:
            return lvls[0]
        if ratio <= 0.40:
            return lvls[1]
        if ratio <= 0.72:
            return lvls[2]
        return lvls[3]

    # Build full rectangular cols x 7 grid cells & per-cell eat animations
    cell_rects: list[str] = []
    cell_styles: list[str] = []
    idx = 0
    for c_i in range(cols):
        for r_i in range(7):
            idx += 1
            cx, cy = cell_xy(c_i, r_i)
            cnt = cell_map.get((c_i, r_i), 0)
            base_col = level_color(cnt)
            pos = (c_i, r_i)
            if pos in eaten_step:
                st = eaten_step[pos]
                p_before = max(0.0, (st - 0.35) / total_steps * 93.0)
                p_hit = (st / total_steps) * 93.0
                p_gone = min(94.5, ((st + 1.1) / total_steps) * 93.0)
                cls = f"c{idx}"
                cell_styles.append(
                    f"@keyframes k{idx}{{0%,{p_before:.2f}%{{fill:{base_col}}}"
                    f"{p_hit:.2f}%{{fill:{t['snake_flash']}}}"
                    f"{p_gone:.2f}%,96.5%{{fill:{t['snake_empty']}}}"
                    f"100%{{fill:{base_col}}}}}"
                    f".{cls}{{animation:k{idx} {anim_dur}s linear infinite}}"
                )
                cell_rects.append(
                    f'<rect class="{cls}" x="{cx:.1f}" y="{cy:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" rx="1.8" fill="{base_col}"/>'
                )
            else:
                cell_rects.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" rx="1.8" fill="{base_col}"/>'
                )

    # Build 6 distinct snake segments (head=0 .. tail=5), strictly non-overlapping at every frame
    seg_styles: list[str] = []
    seg_elems: list[str] = []
    seg_sizes = [11.8, 10.6, 9.6, 8.6, 7.6, 6.6]

    for seg_i, seg_sz in enumerate(seg_sizes):
        seg_coords: list[tuple[float, float]] = []
        inset = (cell_size - seg_sz) / 2
        offset = (snake_len - 1) - seg_i  # head=5, neck=4, ..., tail=0
        for move_i in range(num_moves):
            px, py = cell_xy(*track[move_i + offset])
            seg_coords.append((px + inset, py + inset))

        waypoints = compress_waypoints(seg_coords)
        kf_parts = [
            f"{(si / total_steps) * 93.0:.2f}%{{transform:translate({x:.1f}px,{y:.1f}px)}}"
            for si, x, y in waypoints
        ]
        # Hold final in-bounds position smoothly, then reset cleanly at 98.5%
        last_x, last_y = seg_coords[-1]
        first_x, first_y = seg_coords[0]
        kf_parts.append(f"96.5%{{transform:translate({last_x:.1f}px,{last_y:.1f}px);opacity:1}}")
        kf_parts.append(f"97.8%{{transform:translate({last_x:.1f}px,{last_y:.1f}px);opacity:0}}")
        kf_parts.append(f"98.8%{{transform:translate({first_x:.1f}px,{first_y:.1f}px);opacity:0}}")
        kf_parts.append(f"100%{{transform:translate({first_x:.1f}px,{first_y:.1f}px);opacity:1}}")
        seg_styles.append(
            f"@keyframes sn{seg_i}{{{''.join(kf_parts)}}}"
            f".s{seg_i}{{animation:sn{seg_i} {anim_dur}s linear infinite}}"
        )

        # Render from tail to head so head sits on top
        if seg_i == 0:
            head_elem = (
                f'<g class="s0">'
                f'<rect width="{seg_sz:.1f}" height="{seg_sz:.1f}" rx="2.4" fill="{t["snake_head"]}"/>'
                f'<rect x="2.6" y="3.1" width="2.2" height="2.2" fill="{t["snake_eye"]}"/>'
                f'<rect x="7.0" y="3.1" width="2.2" height="2.2" fill="{t["snake_eye"]}"/>'
                f"</g>"
            )
            seg_elems.append(head_elem)
        else:
            bcol = t["snake_body"][seg_i - 1]
            seg_elems.append(
                f'<rect class="s{seg_i}" width="{seg_sz:.1f}" height="{seg_sz:.1f}" rx="2" fill="{bcol}"/>'
            )

    # Tail rendered first, head rendered last (on top)
    seg_elems.reverse()

    # Legend swatches (bottom right, flush with arena right edge)
    swatch_colors = [t["snake_empty"], *t["snake_levels"]]
    legend_x = w - 160
    legend_y = h - 24
    swatches_svg = "".join(
        f'<rect x="{legend_x + 30 + i * 14}" y="{legend_y}" width="10" height="10" rx="1.5" fill="{col}"/>'
        for i, col in enumerate(swatch_colors)
    )

    progress_w = 664.0
    crimson = t["accents"]["crimson"]["bg"]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Strict-Grid Contribution Snake Animation">
  <defs>
    <clipPath id="snk-frame">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2"/>
    </clipPath>
    <clipPath id="arena-clip">
      <rect x="{grid_x - 2:.1f}" y="{grid_y - 2:.1f}" width="{grid_w + 4:.1f}" height="{grid_h + 4:.1f}" rx="2"/>
    </clipPath>
    <style>
      @keyframes progBar {{
        0% {{ transform: scaleX(0.01); }}
        93% {{ transform: scaleX(1); }}
        97% {{ transform: scaleX(1); opacity: 1; }}
        98.5% {{ transform: scaleX(0.01); opacity: 0; }}
        100% {{ transform: scaleX(0.01); opacity: 1; }}
      }}
      .pbar {{ transform-origin: 24px 0px; animation: progBar {anim_dur}s linear infinite; }}
      {''.join(cell_styles)}
      {''.join(seg_styles)}
      @media (prefers-reduced-motion: reduce) {{
        * {{ animation: none !important; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#snk-frame)">
    <rect width="{w}" height="{h}" fill="{t['paper']}"/>
    <rect x="0" y="0" width="{w}" height="{top_h}" fill="{t['paper_alt']}"/>
    <line x1="0" y1="{top_h}" x2="{w}" y2="{top_h}" stroke="{t['rule']}" stroke-width="1"/>

    <!-- Framed Strict 53x7 Arena -->
    <rect x="{grid_x - 10:.1f}" y="{grid_y - 10:.1f}" width="{grid_w + 20:.1f}" height="{grid_h + 20:.1f}" rx="2" fill="{t['paper_alt']}" stroke="{t['rule_soft']}" stroke-width="1"/>

    <g clip-path="url(#arena-clip)">
      {''.join(cell_rects)}
      {''.join(seg_elems)}
    </g>

    <!-- Bottom Progress Bar & Legend -->
    <line x1="0" y1="{h - 38}" x2="{w}" y2="{h - 38}" stroke="{t['rule_soft']}" stroke-width="1"/>
    <rect x="24" y="{h - 22}" width="{progress_w:.1f}" height="6" fill="{t['snake_empty']}"/>
    <rect class="pbar" x="24" y="{h - 22}" width="{progress_w:.1f}" height="6" fill="{crimson}"/>

    <text x="{legend_x}" y="{legend_y + 9}" font-family="{FONT_MONO}" font-size="10" fill="{t['ink_muted']}">Less</text>
    {swatches_svg}
    <text x="{legend_x + 104}" y="{legend_y + 9}" font-family="{FONT_MONO}" font-size="10" fill="{t['ink_muted']}">More</text>
  </g>

  <!-- Console Top Strip Labels -->
  <text x="20" y="22.5" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="{t['ink']}">Contribution snake</text>
  <text x="{w - 20}" y="22.5" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['ink_sub']}">{metrics['active_days']} active days / {metrics['total_contributions']:,} commits</text>

  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="2" fill="none" stroke="{t['rule']}" stroke-width="1.5"/>
</svg>
"""


def main() -> int:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    token = get_github_token()
    user_data = fetch_github_stats(config["username"], token)
    metrics = process_metrics(user_data, config)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Persist clean summary metrics (omit 371-element raw grid from metrics.json)
    summary = {k: v for k, v in metrics.items() if k != "grid_cells"}
    (OUT_DIR / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    section_headers = [
        ("sec-work", "01", "Selected Work", "Public & private projects"),
        ("sec-stack", "02", "Tech Stack", "Languages, frameworks & engines"),
        ("sec-analytics", "03", "GitHub Activity", "Updated daily"),
        ("sec-snake", "04", "Contribution Snake", "Built from real commit history"),
    ]

    for mode in ("dark", "light"):
        (OUT_DIR / f"masthead-{mode}.svg").write_text(render_masthead(config, metrics, mode), encoding="utf-8")
        (OUT_DIR / f"stack-{mode}.svg").write_text(render_tech_stack(config, mode), encoding="utf-8")
        (OUT_DIR / f"analytics-{mode}.svg").write_text(render_analytics(metrics, mode), encoding="utf-8")
        (OUT_DIR / f"snake-{mode}.svg").write_text(render_strict_snake(metrics, mode), encoding="utf-8")

        for sid, sidx, stitle, snote in section_headers:
            (OUT_DIR / f"{sid}-{mode}.svg").write_text(
                render_section_header(sidx, stitle, snote, mode), encoding="utf-8"
            )

        for link in config["links"]:
            (OUT_DIR / f"btn-{link['id']}-{mode}.svg").write_text(
                render_connect_button(link, mode), encoding="utf-8"
            )
        for proj in config["featured_projects"]:
            (OUT_DIR / f"project-{proj['id']}-{mode}.svg").write_text(
                render_project_card(proj, metrics, mode), encoding="utf-8"
            )
        if config.get("featured_org"):
            org = config["featured_org"]
            (OUT_DIR / f"project-{org['id']}-{mode}.svg").write_text(
                render_org_card(org, mode), encoding="utf-8"
            )

    print(
        f"Generated profile SVGs for @{config['username']} "
        f"(contribs={metrics['total_contributions']}, active_days={metrics['active_days']}, "
        f"streak={metrics['current_streak']}/{metrics['longest_streak']}, "
        f"private_scope={metrics['has_private_scope']})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
