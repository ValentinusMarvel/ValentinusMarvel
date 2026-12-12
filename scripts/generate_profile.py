#!/usr/bin/env python3
"""
Bento Studio Colorful — Dynamic GitHub Profile SVG Generator.
Zero external dependencies (Python 3 standard library only).
Fetches live GitHub GraphQL telemetry and renders adaptive Dark + Light SVGs.
"""

from __future__ import annotations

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

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif"
FONT_MONO = "'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "bg": "#0F141F",
        "card": "#151C2B",
        "card_alt": "#1A2234",
        "border": "#263147",
        "border_soft": "#1F293D",
        "text": "#F8FAFC",
        "text_sub": "#94A3B8",
        "text_muted": "#64748B",
        "dot": "#2A3650",
        "bar_track": "#1E293B",
        "accents": {
            "cyan": {"fg": "#22D3EE", "bg": "#0E2936", "border": "#164E63"},
            "violet": {"fg": "#A78BFA", "bg": "#211A3D", "border": "#4C1D95"},
            "emerald": {"fg": "#34D399", "bg": "#0D2B24", "border": "#065F46"},
            "amber": {"fg": "#FBBF24", "bg": "#2E220D", "border": "#78350F"},
            "coral": {"fg": "#FB7185", "bg": "#311420", "border": "#881337"},
        },
        "aurora": ("#06B6D4", "#8B5CF6", "#10B981", "#F43F5E"),
        "aurora_opacity": (0.28, 0.26, 0.22, 0.16),
    },
    "light": {
        "bg": "#FFFFFF",
        "card": "#FFFFFF",
        "card_alt": "#F8FAFC",
        "border": "#E2E8F0",
        "border_soft": "#EDF2F7",
        "text": "#0F172A",
        "text_sub": "#475569",
        "text_muted": "#64748B",
        "dot": "#CBD5E1",
        "bar_track": "#E2E8F0",
        "accents": {
            "cyan": {"fg": "#0891B2", "bg": "#ECFEFF", "border": "#A5F3FC"},
            "violet": {"fg": "#7C3AED", "bg": "#F5F3FF", "border": "#DDD6FE"},
            "emerald": {"fg": "#059669", "bg": "#ECFDF5", "border": "#A7F3D0"},
            "amber": {"fg": "#D97706", "bg": "#FFFBEB", "border": "#FDE68A"},
            "coral": {"fg": "#E11D48", "bg": "#FFF1F2", "border": "#FECDD3"},
        },
        "aurora": ("#22D3EE", "#A78BFA", "#34D399", "#FB7185"),
        "aurora_opacity": (0.22, 0.20, 0.18, 0.14),
    },
}

LANG_COLORS: dict[str, str] = {
    "Python": "#38BDF8",
    "C#": "#34D399",
    "TypeScript": "#818CF8",
    "JavaScript": "#FBBF24",
    "PHP": "#A78BFA",
    "Java": "#FB923C",
    "Go": "#22D3EE",
    "ShaderLab": "#F472B6",
    "HLSL": "#FB7185",
    "Rust": "#F97316",
    "Kotlin": "#C084FC",
    "CSS": "#60A5FA",
    "HTML": "#F87171",
    "Blade": "#E879F9",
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


def approx_text_width(text: str, font_size: float, mono: bool = False) -> float:
    factor = 0.62 if mono else 0.56
    return len(text) * font_size * factor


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
            "User-Agent": "bento-studio-profile-generator",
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


def compute_streaks(weeks: list[dict[str, Any]]) -> tuple[int, int, list[int]]:
    days: list[tuple[str, int]] = []
    weekly_totals: list[int] = []
    for week in weeks:
        w_sum = 0
        for day in week.get("contributionDays", []):
            cnt = int(day.get("contributionCount", 0))
            days.append((day["date"], cnt))
            w_sum += cnt
        weekly_totals.append(w_sum)

    longest = 0
    running = 0
    for _, cnt in days:
        if cnt > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    # Current streak: count backwards from today (allowing today to be 0 if yesterday > 0)
    current = 0
    if days:
        idx = len(days) - 1
        if days[idx][1] == 0 and idx > 0 and days[idx - 1][1] > 0:
            idx -= 1
        while idx >= 0 and days[idx][1] > 0:
            current += 1
            idx -= 1

    return current, longest, weekly_totals[-16:]


def process_metrics(user: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    contrib = user["contributionsCollection"]
    cal = contrib["contributionCalendar"]
    weeks = cal.get("weeks", [])
    current_streak, longest_streak, last_16_weeks = compute_streaks(weeks)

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
            # Normalize notebook JSON metadata bloat into Python code weight
            if lname == "Jupyter Notebook":
                lang_bytes["Python"] = lang_bytes.get("Python", 0) + int(size * 0.22)
            elif lname == "Blade":
                lang_bytes["PHP"] = lang_bytes.get("PHP", 0) + size
            elif lname in ("Batchfile", "Shell", "PowerShell", "Dockerfile"):
                continue
            else:
                lang_bytes[lname] = lang_bytes.get(lname, 0) + size

    # If running with default GITHUB_TOKEN (no private repo scope), merge verified private snapshot
    if not has_private_repos:
        for lname, size in config.get("private_language_snapshot", {}).items():
            lang_bytes[lname] = lang_bytes.get(lname, 0) + int(size)

    # Sort and take top 8 languages
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top_langs_raw = sorted_langs[:8]
    total_bytes = sum(v for _, v in top_langs_raw) or 1
    top_languages = [
        {
            "name": name,
            "bytes": size,
            "pct": (size / total_bytes) * 100.0,
            "color": LANG_COLORS.get(name, "#94A3B8"),
        }
        for name, size in top_langs_raw
    ]

    total_commits = int(contrib.get("totalCommitContributions", 0)) + int(
        contrib.get("restrictedContributionsCount", 0)
    )
    repo_count = max(int(user["repositories"]["totalCount"]), len(repos))
    if not has_private_repos:
        # Include the 3 known private original repositories when running under public-only token
        repo_count = max(repo_count, len(repos) + 3)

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
    }


def discipline_icon_svg(accent: str, x: float, y: float, color: str) -> str:
    if accent == "cyan":
        # Neural network / AI nodes icon
        return (
            f'<g transform="translate({x},{y})" stroke="{color}" stroke-width="1.6" fill="none" stroke-linecap="round">'
            f'<circle cx="4" cy="4" r="2.2"/><circle cx="14" cy="3" r="2.2"/>'
            f'<circle cx="14" cy="13" r="2.2"/><circle cx="4" cy="14" r="2.2"/>'
            f'<line x1="6.1" y1="4.4" x2="11.9" y2="3.4"/>'
            f'<line x1="5.8" y1="5.5" x2="12.2" y2="11.6"/>'
            f'<line x1="6.1" y1="13.5" x2="11.9" y2="13.1"/>'
            f'<line x1="5.8" y1="12.5" x2="12.2" y2="4.6"/>'
            f"</g>"
        )
    if accent == "violet":
        # 3D Cube / WebXR icon
        return (
            f'<g transform="translate({x},{y})" stroke="{color}" stroke-width="1.6" fill="none" stroke-linejoin="round" stroke-linecap="round">'
            f'<polygon points="9,1 16.5,5.2 16.5,12.8 9,17 1.5,12.8 1.5,5.2"/>'
            f'<polyline points="1.5,5.2 9,9.3 16.5,5.2"/>'
            f'<line x1="9" y1="9.3" x2="9" y2="17"/>'
            f"</g>"
        )
    # Gamepad / Indie Game Dev icon (emerald)
    return (
        f'<g transform="translate({x},{y})" stroke="{color}" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round">'
        f'<rect x="1.5" y="4" width="15" height="10" rx="4.5"/>'
        f'<line x1="5.5" y1="7.2" x2="5.5" y2="10.8"/>'
        f'<line x1="3.7" y1="9" x2="7.3" y2="9"/>'
        f'<circle cx="12.2" cy="8" r="0.9" fill="{color}" stroke="none"/>'
        f'<circle cx="14" cy="10" r="0.9" fill="{color}" stroke="none"/>'
        f"</g>"
    )


def render_hero(config: dict[str, Any], metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    a1, a2, a3, a4 = t["aurora"]
    o1, o2, o3, o4 = t["aurora_opacity"]
    cyan = t["accents"]["cyan"]
    violet = t["accents"]["violet"]
    emerald = t["accents"]["emerald"]

    status_text = config["status_badge"]
    status_w = approx_text_width(status_text, 10.5, mono=True) + 34

    handle_text = f"@{config['username']}  ·  {metrics['total_contributions']:,} contribs / yr"
    handle_w = approx_text_width(handle_text, 11, mono=True) + 26

    # Bottom 3 discipline pills inside Hero
    pills = [
        ("Deep Learning & Privacy ML", "cyan"),
        ("Full-Stack, Microservices & WebXR", "violet"),
        ("Unity 2D/3D & Custom Shaders", "emerald"),
    ]
    pill_svgs: list[str] = []
    px = 36.0
    py = 196.0
    for label, acc_key in pills:
        acc = t["accents"][acc_key]
        pw = approx_text_width(label, 12.0) + 36
        pill_svgs.append(
            f'<g transform="translate({px:.1f},{py:.1f})">'
            f'<rect width="{pw:.1f}" height="30" rx="15" fill="{acc["bg"]}" stroke="{acc["border"]}" stroke-width="1"/>'
            f'<circle cx="14" cy="15" r="3.5" fill="{acc["fg"]}"/>'
            f'<text x="25" y="19.2" font-family="{FONT_SANS}" font-size="12" font-weight="600" fill="{acc["fg"]}">{esc(label)}</text>'
            f"</g>"
        )
        px += pw + 10

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="252" viewBox="0 0 880 252" role="img" aria-label="{esc(config['display_name'])} — {esc(config['tagline'])}">
  <defs>
    <clipPath id="hero-clip">
      <rect x="0.5" y="0.5" width="879" height="251" rx="20"/>
    </clipPath>
    <pattern id="dot-grid" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="{t['dot']}" opacity="0.55"/>
    </pattern>
    <radialGradient id="orb1" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{a1}" stop-opacity="{o1}"/>
      <stop offset="100%" stop-color="{a1}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orb2" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{a2}" stop-opacity="{o2}"/>
      <stop offset="100%" stop-color="{a2}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orb3" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{a3}" stop-opacity="{o3}"/>
      <stop offset="100%" stop-color="{a3}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orb4" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{a4}" stop-opacity="{o4}"/>
      <stop offset="100%" stop-color="{a4}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accent-line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{cyan['fg']}"/>
      <stop offset="50%" stop-color="{violet['fg']}"/>
      <stop offset="100%" stop-color="{emerald['fg']}"/>
    </linearGradient>
    <style>
      @keyframes driftA {{
        0%, 100% {{ transform: translate(0px, 0px) scale(1); }}
        50% {{ transform: translate(28px, -16px) scale(1.08); }}
      }}
      @keyframes driftB {{
        0%, 100% {{ transform: translate(0px, 0px) scale(1); }}
        50% {{ transform: translate(-24px, 18px) scale(1.06); }}
      }}
      @keyframes driftC {{
        0%, 100% {{ transform: translate(0px, 0px) scale(1); }}
        50% {{ transform: translate(18px, 14px) scale(1.1); }}
      }}
      @keyframes pulseDot {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.35; }}
      }}
      .orb-a {{ animation: driftA 11s ease-in-out infinite; transform-origin: 180px 60px; }}
      .orb-b {{ animation: driftB 13s ease-in-out infinite; transform-origin: 690px 80px; }}
      .orb-c {{ animation: driftC 15s ease-in-out infinite; transform-origin: 500px 220px; }}
      .pulse {{ animation: pulseDot 2.4s ease-in-out infinite; }}
    </style>
  </defs>

  <g clip-path="url(#hero-clip)">
    <rect width="880" height="252" fill="{t['bg']}"/>
    <rect width="880" height="252" fill="url(#dot-grid)"/>
    <circle class="orb-a" cx="160" cy="45" r="240" fill="url(#orb1)"/>
    <circle class="orb-b" cx="715" cy="58" r="260" fill="url(#orb2)"/>
    <circle class="orb-c" cx="480" cy="235" r="220" fill="url(#orb3)"/>
    <circle cx="820" cy="220" r="160" fill="url(#orb4)"/>
    <rect x="0" y="0" width="880" height="4" fill="url(#accent-line)"/>
  </g>

  <rect x="0.5" y="0.5" width="879" height="251" rx="20" fill="none" stroke="{t['border']}" stroke-width="1"/>

  <!-- Top Status Row -->
  <g transform="translate(36, 28)">
    <rect width="{status_w:.1f}" height="26" rx="13" fill="{emerald['bg']}" stroke="{emerald['border']}" stroke-width="1"/>
    <circle class="pulse" cx="14" cy="13" r="4" fill="{emerald['fg']}"/>
    <text x="25" y="16.8" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" letter-spacing="0.4" fill="{emerald['fg']}">{esc(status_text)}</text>
  </g>

  <g transform="translate({844 - handle_w:.1f}, 28)">
    <rect width="{handle_w:.1f}" height="26" rx="13" fill="{t['card_alt']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="{handle_w / 2:.1f}" y="16.8" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" font-weight="500" fill="{t['text_sub']}">{esc(handle_text)}</text>
  </g>

  <!-- Main Display Name -->
  <text x="36" y="114" font-family="{FONT_SANS}" font-size="40" font-weight="800" letter-spacing="-0.8" fill="{t['text']}">{esc(config['display_name'])}</text>
  <rect x="36" y="128" width="136" height="4" rx="2" fill="url(#accent-line)"/>

  <!-- Crisp Subtitle -->
  <text x="36" y="164" font-family="{FONT_SANS}" font-size="15.5" font-weight="500" fill="{t['text_sub']}">{esc(config['tagline'])}</text>

  <!-- Discipline Chips -->
  {''.join(pill_svgs)}
</svg>
"""


def link_icon_svg(link_id: str, color: str) -> str:
    if link_id == "email":
        return (
            f'<g transform="translate(15, 16)" stroke="{color}" stroke-width="1.7" fill="none" stroke-linecap="round" stroke-linejoin="round">'
            f'<rect x="1" y="3" width="18" height="13" rx="2.5"/>'
            f'<polyline points="2,4.5 10,10.5 18,4.5"/>'
            f"</g>"
        )
    if link_id == "itch":
        return (
            f'<g transform="translate(15, 16)" stroke="{color}" stroke-width="1.7" fill="none" stroke-linecap="round" stroke-linejoin="round">'
            f'<rect x="1.5" y="4.5" width="17" height="11" rx="4.5"/>'
            f'<line x1="6" y1="8" x2="6" y2="12"/><line x1="4" y1="10" x2="8" y2="10"/>'
            f'<circle cx="13" cy="9" r="1" fill="{color}" stroke="none"/>'
            f'<circle cx="15" cy="11" r="1" fill="{color}" stroke="none"/>'
            f"</g>"
        )
    # Kaggle K / trophy chart icon
    return (
        f'<g transform="translate(15, 16)" stroke="{color}" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round">'
        f'<line x1="4.5" y1="3" x2="4.5" y2="16.5"/>'
        f'<polyline points="14,3.5 5.5,10 14.5,16.5"/>'
        f"</g>"
    )


def render_connect_button(link: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    acc = t["accents"][link["accent"]]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="284" height="52" viewBox="0 0 284 52" role="img" aria-label="{esc(link['label'])}: {esc(link['sub'])}">
  <rect x="0.5" y="0.5" width="283" height="51" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <rect x="8" y="8" width="36" height="36" rx="10" fill="{acc['bg']}" stroke="{acc['border']}" stroke-width="1"/>
  {link_icon_svg(link['id'], acc['fg'])}
  <text x="56" y="23" font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="{t['text']}">{esc(link['label'])}</text>
  <text x="56" y="39" font-family="{FONT_MONO}" font-size="10.5" fill="{t['text_sub']}">{esc(link['sub'])}</text>
  <text x="266" y="30" text-anchor="end" font-family="{FONT_SANS}" font-size="14" font-weight="700" fill="{acc['fg']}">&#8599;</text>
</svg>
"""


def render_focus_pillars(config: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    card_w = 284
    gap = 14
    card_h = 176
    cards: list[str] = []

    for idx, d in enumerate(config["disciplines"]):
        x = idx * (card_w + gap)
        acc = t["accents"][d["accent"]]
        lines_svg = "".join(
            f'<text x="20" y="{106 + i * 19}" font-family="{FONT_SANS}" font-size="12.5" fill="{t["text_sub"]}">{esc(line)}</text>'
            for i, line in enumerate(d["lines"])
        )
        cards.append(
            f'<g transform="translate({x}, 0)">'
            f'<clipPath id="fc-{idx}"><rect x="0.5" y="0.5" width="{card_w - 1}" height="{card_h - 1}" rx="16"/></clipPath>'
            f'<g clip-path="url(#fc-{idx})">'
            f'<rect width="{card_w}" height="{card_h}" fill="{t["card"]}"/>'
            f'<rect x="0" y="0" width="{card_w}" height="3.5" fill="{acc["fg"]}"/>'
            f"</g>"
            f'<rect x="0.5" y="0.5" width="{card_w - 1}" height="{card_h - 1}" rx="16" fill="none" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="20" y="22" width="34" height="34" rx="10" fill="{acc["bg"]}" stroke="{acc["border"]}" stroke-width="1"/>'
            f"{discipline_icon_svg(d['accent'], 28, 30, acc['fg'])}"
            f'<text x="66" y="35" font-family="{FONT_MONO}" font-size="10" font-weight="600" letter-spacing="0.5" fill="{acc["fg"]}">0{idx + 1} · PILLAR</text>'
            f'<text x="66" y="52" font-family="{FONT_SANS}" font-size="14" font-weight="700" fill="{t["text"]}">{esc(d["title"])}</text>'
            f'<line x1="20" y1="74" x2="{card_w - 20}" y2="74" stroke="{t["border_soft"]}" stroke-width="1"/>'
            f"{lines_svg}"
            f"</g>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{card_h}" viewBox="0 0 880 {card_h}" role="img" aria-label="Core Engineering Pillars">
  {''.join(cards)}
</svg>
"""


def render_project_card(proj: dict[str, Any], metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    acc = t["accents"][proj["accent"]]
    w, h = 432, 212
    stars = metrics["repo_stars"].get(proj["repo"], 0)

    badge_w = approx_text_width(proj["badge"], 9.5, mono=True) + 20
    lines_svg = "".join(
        f'<text x="22" y="{104 + i * 18.5}" font-family="{FONT_SANS}" font-size="12.5" fill="{t["text_sub"]}">{esc(line)}</text>'
        for i, line in enumerate(proj["lines"])
    )

    # Dynamic pill layout along bottom row
    tag_svgs: list[str] = []
    tx = 22.0
    ty = 166.0
    max_tag_x = 315.0 if stars > 0 else 342.0
    for tag in proj["tags"]:
        tw = approx_text_width(tag, 10.5, mono=True) + 18
        if tx + tw > max_tag_x:
            break
        tag_svgs.append(
            f'<g transform="translate({tx:.1f},{ty:.1f})">'
            f'<rect width="{tw:.1f}" height="24" rx="12" fill="{t["card_alt"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{tw / 2:.1f}" y="15.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" font-weight="500" fill="{t["text_sub"]}">{esc(tag)}</text>'
            f"</g>"
        )
        tx += tw + 7

    cta_text = "Repo ↗" if proj["url"].startswith("https://github.com") else ("itch.io ↗" if proj["url"] else "Showcase")
    if stars > 0:
        cta_text = f"★ {stars} · {cta_text}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(proj['title'])}">
  <defs>
    <clipPath id="pc-{esc(proj['id'])}">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16"/>
    </clipPath>
  </defs>
  <g clip-path="url(#pc-{esc(proj['id'])})">
    <rect width="{w}" height="{h}" fill="{t['card']}"/>
    <rect x="0" y="0" width="{w}" height="4" fill="{acc['fg']}"/>
  </g>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16" fill="none" stroke="{t['border']}" stroke-width="1"/>

  <!-- Repo + Status Badge -->
  <circle cx="28" cy="30" r="4" fill="{acc['fg']}"/>
  <text x="39" y="34" font-family="{FONT_MONO}" font-size="11" font-weight="600" fill="{t['text_muted']}">{esc(proj['repo'])}</text>
  <g transform="translate({w - 22 - badge_w:.1f}, 19)">
    <rect width="{badge_w:.1f}" height="22" rx="11" fill="{acc['bg']}" stroke="{acc['border']}" stroke-width="1"/>
    <text x="{badge_w / 2:.1f}" y="14.3" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{acc['fg']}">{esc(proj['badge'])}</text>
  </g>

  <!-- Title & Description -->
  <text x="22" y="72" font-family="{FONT_SANS}" font-size="17" font-weight="700" fill="{t['text']}">{esc(proj['title'])}</text>
  {lines_svg}

  <!-- Divider & Footer -->
  <line x1="22" y1="154" x2="{w - 22}" y2="154" stroke="{t['border_soft']}" stroke-width="1"/>
  {''.join(tag_svgs)}
  <text x="{w - 22}" y="182" text-anchor="end" font-family="{FONT_MONO}" font-size="11" font-weight="600" fill="{acc['fg']}">{esc(cta_text)}</text>
</svg>
"""


def render_tech_stack(config: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    sub_w, sub_h = 432, 122
    gap = 16
    total_h = sub_h * 2 + gap
    boxes: list[str] = []

    for idx, group in enumerate(config["tech_stack"]):
        col = idx % 2
        row = idx // 2
        gx = col * (sub_w + gap)
        gy = row * (sub_h + gap)
        acc = t["accents"][group["accent"]]

        chips: list[str] = []
        cx = 22.0
        cy = 50.0
        max_x = sub_w - 20.0
        for item in group["items"]:
            cw = approx_text_width(item, 11.2, mono=False) + 22
            if cx + cw > max_x:
                cx = 22.0
                cy += 31.0
            chips.append(
                f'<g transform="translate({cx:.1f},{cy:.1f})">'
                f'<rect width="{cw:.1f}" height="24" rx="8" fill="{acc["bg"]}" stroke="{acc["border"]}" stroke-width="1"/>'
                f'<text x="{cw / 2:.1f}" y="15.8" text-anchor="middle" font-family="{FONT_SANS}" font-size="11.2" font-weight="600" fill="{acc["fg"]}">{esc(item)}</text>'
                f"</g>"
            )
            cx += cw + 7.5

        boxes.append(
            f'<g transform="translate({gx},{gy})">'
            f'<rect x="0.5" y="0.5" width="{sub_w - 1}" height="{sub_h - 1}" rx="16" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<rect x="14" y="18" width="4" height="18" rx="2" fill="{acc["fg"]}"/>'
            f'<text x="27" y="32" font-family="{FONT_SANS}" font-size="14" font-weight="700" fill="{t["text"]}">{esc(group["category"])}</text>'
            f'<text x="{sub_w - 20}" y="31" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_muted"]}">{len(group["items"])} tools</text>'
            f"{''.join(chips)}"
            f"</g>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{total_h}" viewBox="0 0 880 {total_h}" role="img" aria-label="Technology Stack Matrix">
  {''.join(boxes)}
</svg>
"""


def render_analytics(metrics: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    h = 318
    left_w = 468
    gap = 16
    right_w = 880 - left_w - gap  # 396
    cyan = t["accents"]["cyan"]
    violet = t["accents"]["violet"]
    emerald = t["accents"]["emerald"]
    amber = t["accents"]["amber"]

    # KPI 2x2 grid inside Left Card
    kpis = [
        ("Yearly Contributions", f"{metrics['total_contributions']:,}", "last 12 months", "cyan"),
        ("Streak (Curr / Best)", f"{metrics['current_streak']}d / {metrics['longest_streak']}d", "active cadence", "amber"),
        ("Pull Requests", f"{metrics['total_prs']:,}", f"{metrics['total_commits']:,} total commits", "violet"),
        ("Original Repos", f"{metrics['repo_count']}", f"{metrics['total_stars']} stars · {metrics['followers']} followers", "emerald"),
    ]
    kpi_svgs: list[str] = []
    kw, kh = 208, 66
    for idx, (label, val, sub, acc_key) in enumerate(kpis):
        col = idx % 2
        row = idx // 2
        kx = 20 + col * (kw + 12)
        ky = 58 + row * (kh + 10)
        acc = t["accents"][acc_key]
        kpi_svgs.append(
            f'<g transform="translate({kx},{ky})">'
            f'<rect x="0.5" y="0.5" width="{kw - 1}" height="{kh - 1}" rx="12" fill="{t["card_alt"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<circle cx="14" cy="18" r="3.5" fill="{acc["fg"]}"/>'
            f'<text x="24" y="21.5" font-family="{FONT_SANS}" font-size="10.8" font-weight="600" fill="{t["text_sub"]}">{esc(label)}</text>'
            f'<text x="14" y="45" font-family="{FONT_MONO}" font-size="17" font-weight="700" fill="{t["text"]}">{esc(val)}</text>'
            f'<text x="14" y="58" font-family="{FONT_SANS}" font-size="10" fill="{t["text_muted"]}">{esc(sub)}</text>'
            f"</g>"
        )

    # 16-week activity spark-bars
    weekly = metrics["weekly_16"] or [0] * 16
    peak = max(max(weekly), 1)
    bar_area_x = 22
    bar_area_y = 226
    bar_area_w = left_w - 44  # 424
    bar_max_h = 62
    n_bars = len(weekly)
    bar_gap = 6
    bar_w = (bar_area_w - bar_gap * (n_bars - 1)) / max(n_bars, 1)

    bars_svg: list[str] = []
    sqrt_peak = math.sqrt(peak)
    for i, val in enumerate(weekly):
        bx = bar_area_x + i * (bar_w + bar_gap)
        bh = max(6.0, (math.sqrt(val) / sqrt_peak) * bar_max_h) if val > 0 else 4.0
        by = bar_area_y + (bar_max_h - bh)
        opacity = "0.28" if val == 0 else "0.95"
        bars_svg.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="4" fill="url(#spark-grad)" opacity="{opacity}"/>'
        )

    # Right Card — Language Footprint
    langs = metrics["top_languages"]
    bar_x = 22.0
    bar_y = 66.0
    bar_total_w = right_w - 44.0  # 352
    seg_svgs: list[str] = []
    sx = bar_x
    for item in langs:
        sw = max(3.0, (item["pct"] / 100.0) * bar_total_w)
        seg_svgs.append(
            f'<rect x="{sx:.2f}" y="{bar_y:.1f}" width="{sw + 0.6:.2f}" height="12" fill="{item["color"]}"/>'
        )
        sx += sw

    # 2-column language legend (4 rows x 2 cols)
    legend_svgs: list[str] = []
    col_w = 168
    for idx, item in enumerate(langs[:8]):
        col = idx % 2
        row = idx // 2
        lx = 22 + col * (col_w + 16)
        ly = 104 + row * 42
        pct_str = f"{item['pct']:.1f}%"
        mini_bar_w = max(8.0, (item["pct"] / max(langs[0]["pct"], 1.0)) * (col_w - 4))
        legend_svgs.append(
            f'<g transform="translate({lx},{ly})">'
            f'<circle cx="5" cy="8" r="4.5" fill="{item["color"]}"/>'
            f'<text x="16" y="12" font-family="{FONT_SANS}" font-size="12.5" font-weight="600" fill="{t["text"]}">{esc(item["name"])}</text>'
            f'<text x="{col_w - 2}" y="12" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" fill="{t["text_sub"]}">{pct_str}</text>'
            f'<rect x="0" y="21" width="{col_w - 2}" height="5" rx="2.5" fill="{t["bar_track"]}"/>'
            f'<rect x="0" y="21" width="{mini_bar_w:.1f}" height="5" rx="2.5" fill="{item["color"]}" opacity="0.9"/>'
            f"</g>"
        )

    updated_label = f"Updated {metrics['updated_date']}"
    updated_w = approx_text_width(updated_label, 10, mono=True) + 18

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{h}" viewBox="0 0 880 {h}" role="img" aria-label="Live GitHub Analytics and Language Footprint">
  <defs>
    <linearGradient id="spark-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{cyan['fg']}"/>
      <stop offset="50%" stop-color="{violet['fg']}"/>
      <stop offset="100%" stop-color="{emerald['fg']}"/>
    </linearGradient>
    <clipPath id="lang-bar-clip">
      <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_total_w:.1f}" height="12" rx="6"/>
    </clipPath>
  </defs>

  <!-- Left Bento: GitHub Telemetry -->
  <g>
    <rect x="0.5" y="0.5" width="{left_w - 1}" height="{h - 1}" rx="18" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="20" y="34" font-family="{FONT_SANS}" font-size="15.5" font-weight="700" fill="{t['text']}">GitHub Telemetry</text>
    <g transform="translate({left_w - 20 - updated_w:.1f}, 17)">
      <rect width="{updated_w:.1f}" height="22" rx="11" fill="{cyan['bg']}" stroke="{cyan['border']}" stroke-width="1"/>
      <text x="{updated_w / 2:.1f}" y="14.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="600" fill="{cyan['fg']}">{esc(updated_label)}</text>
    </g>

    {''.join(kpi_svgs)}

    <text x="22" y="216" font-family="{FONT_SANS}" font-size="11.5" font-weight="600" fill="{t['text_sub']}">16-Week Contribution Pulse</text>
    <text x="{left_w - 22}" y="216" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['text_muted']}">peak {peak} / wk</text>
    <line x1="22" y1="292" x2="{left_w - 22}" y2="292" stroke="{t['border_soft']}" stroke-width="1"/>
    {''.join(bars_svg)}
  </g>

  <!-- Right Bento: Language Footprint -->
  <g transform="translate({left_w + gap}, 0)">
    <rect x="0.5" y="0.5" width="{right_w - 1}" height="{h - 1}" rx="18" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
    <text x="22" y="34" font-family="{FONT_SANS}" font-size="15.5" font-weight="700" fill="{t['text']}">Language Footprint</text>
    <text x="22" y="51" font-family="{FONT_SANS}" font-size="11.5" fill="{t['text_muted']}">Weighted across original repositories</text>

    <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_total_w:.1f}" height="12" rx="6" fill="{t['bar_track']}"/>
    <g clip-path="url(#lang-bar-clip)">
      {''.join(seg_svgs)}
    </g>

    {''.join(legend_svgs)}

    <line x1="22" y1="276" x2="{right_w - 22}" y2="276" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="22" y="298" font-family="{FONT_MONO}" font-size="10.5" fill="{t['text_muted']}">Auto-synced daily via GitHub Actions</text>
    <circle cx="{right_w - 26}" cy="294" r="4" fill="{emerald['fg']}"/>
  </g>
</svg>
"""


def main() -> int:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    token = get_github_token()
    user_data = fetch_github_stats(config["username"], token)
    metrics = process_metrics(user_data, config)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    for mode in ("dark", "light"):
        (OUT_DIR / f"hero-{mode}.svg").write_text(render_hero(config, metrics, mode), encoding="utf-8")
        (OUT_DIR / f"focus-{mode}.svg").write_text(render_focus_pillars(config, mode), encoding="utf-8")
        (OUT_DIR / f"stack-{mode}.svg").write_text(render_tech_stack(config, mode), encoding="utf-8")
        (OUT_DIR / f"analytics-{mode}.svg").write_text(render_analytics(metrics, mode), encoding="utf-8")

        for link in config["links"]:
            (OUT_DIR / f"btn-{link['id']}-{mode}.svg").write_text(
                render_connect_button(link, mode), encoding="utf-8"
            )
        for proj in config["featured_projects"]:
            (OUT_DIR / f"project-{proj['id']}-{mode}.svg").write_text(
                render_project_card(proj, metrics, mode), encoding="utf-8"
            )

    print(
        f"Generated Bento Studio SVGs for @{config['username']} "
        f"(contribs={metrics['total_contributions']}, streak={metrics['current_streak']}/{metrics['longest_streak']}, "
        f"private_scope={metrics['has_private_scope']})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
