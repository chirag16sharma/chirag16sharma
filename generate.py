import html
import math
import os
import random
import textwrap
from datetime import datetime, timezone
import requests

USERNAME = "chirag16sharma"
FULL_NAME = "Chirag Sharma"
TAGLINE = "AWS Cloud • AI/ML Systems • Full-Stack Web Development"
MOTTO = "Code with purpose. Build with precision. Turn every problem you see into something better."
EMAIL = "chirag1616sharma@gmail.com"
PINNED_REPOS = ["AEGIS", "AstraOps"]
EXTRA_TOOLS = ["AWS", "Spring Boot", "SQL", "Node.js", "Docker", "Git", "Python", "Java"]

# Ambient mode: adds idle-state motion (breathing glows, drifting specks) on top
# of the one-shot load-in animations, so cards still feel alive after load.
# Toggle off (set False) for a fully static, load-once render.
AMBIENT_MODE = True

# Fallback metadata used only when GitHub returns empty fields on the default branch
REPO_OVERRIDES = {
    "aegis": {
        "description": "Public infrastructure asset monitoring and maintenance tracking platform.",
        "topics": ["java", "spring-boot", "sql"],
        "language": "Java",
        "language_bytes": {"Java": 65, "SQL": 20, "HTML": 15},
    }
}

TOKEN = os.getenv("GITHUB_TOKEN")
HEADERS = {
    "Accept": "application/vnd.github+json",
    "Authorization": f"Bearer {TOKEN}" if TOKEN else "",
}

LANG_COLORS = {
    "Python": "#38bdf8",
    "Java": "#3b82f6",
    "JavaScript": "#facc15",
    "TypeScript": "#60a5fa",
    "HTML": "#f97316",
    "CSS": "#a855f7",
    "C": "#94a3b8",
    "C++": "#f472b6",
    "SQL": "#2dd4bf",
    "Shell": "#4ade80",
}
DEFAULT_COLOR = "#94a3b8"

THEMES = {
    "dark": {
        "bg1": "#050814",
        "bg2": "#090e1d",
        "surface": "#0f172a",
        "border": "#232d45",
        "divider": "#1e293b",
        "text": "#ffffff",
        "text_body": "#cbd5e1",
        "text_muted": "#94a3b8",
        "text_dim": "#64748b",
        "accent": "#38bdf8",
        "accent2": "#a855f7",
        "star_core": "#ffffff",
        "heat": ["#0f172a", "#1e3a5f", "#2563eb", "#7c3aed", "#38bdf8"],
        "labels": ["#38bdf8", "#f97316", "#a855f7", "#4ade80", "#facc15", "#f472b6"],
    },
    "light": {
        "bg1": "#faf5ee",
        "bg2": "#f2e8da",
        "surface": "#ebe0cf",
        "border": "#d6c3a8",
        "divider": "#dccbb2",
        "text": "#2c1e16",
        "text_body": "#4a3528",
        "text_muted": "#6e5443",
        "text_dim": "#8d725f",
        "accent": "#9a5b2c",
        "accent2": "#7b4b2a",
        "star_core": "#2c1e16",
        "heat": ["#e6d8c3", "#d4b48c", "#b88454", "#9a5b2c", "#5c341a"],
        "labels": ["#9a5b2c", "#b45309", "#6d28d9", "#15803d", "#0369a1", "#be123c"],
    },
}


def esc(text: str) -> str:
    return html.escape(str(text or ""))


def format_updated(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y")
    except Exception:
        return "Recently"


# ---------- DATA FETCHING ----------

def fetch_repos(username: str) -> list[dict]:
    url = f"https://api.github.com/users/{username}/repos"
    params = {"per_page": 100, "sort": "updated", "type": "owner"}
    resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
    resp.raise_for_status()
    return [r for r in resp.json() if not r.get("fork")]


def compute_language_stats(repos: list[dict]) -> dict[str, float]:
    totals = {}
    for repo in repos:
        resp = requests.get(repo["languages_url"], headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            continue
        repo_langs = resp.json()
        repo["language_bytes"] = repo_langs
        for lang, byte_count in repo_langs.items():
            totals[lang] = totals.get(lang, 0) + byte_count

    grand_total = sum(totals.values())
    if grand_total == 0:
        return {}

    sorted_langs = sorted(totals.items(), key=lambda item: item[1], reverse=True)
    return {lang: round((b / grand_total) * 100, 1) for lang, b in sorted_langs}


def fetch_contributions(username: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        contributionsCollection {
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
      }
    }
    """
    resp = requests.post(
        "https://api.github.com/graphql",
        json={"query": query, "variables": {"login": username}},
        headers=HEADERS,
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()["data"]["user"]
    calendar = data["contributionsCollection"]["contributionCalendar"]
    return {
        "followers": data["followers"]["totalCount"],
        "total_contributions": calendar["totalContributions"],
        "weeks": calendar["weeks"],
        "days": [d for w in calendar["weeks"] for d in w["contributionDays"]],
    }


def compute_streaks(days: list[dict]) -> tuple[int, int]:
    longest = current = 0
    for day in days:
        if day["contributionCount"] > 0:
            current += 1
            longest = max(longest, current)
        else:
            current = 0

    active = 0
    for day in reversed(days):
        if day["contributionCount"] > 0:
            active += 1
        elif day is days[-1]:
            continue
        else:
            break

    return longest, active


def pick_featured_repos(repos: list[dict], count: int = 2) -> list[dict]:
    by_name = {r["name"].lower(): r for r in repos}
    selected = []
    for name in PINNED_REPOS:
        repo = by_name.get(name.lower())
        if repo and repo not in selected:
            selected.append(repo)

    fallback = sorted(repos, key=lambda r: (r["stargazers_count"], r["updated_at"]), reverse=True)
    for repo in fallback:
        if len(selected) >= count:
            break
        if repo not in selected:
            selected.append(repo)
    return selected[:count]


def collect_profile_data() -> dict:
    repos = fetch_repos(USERNAME)
    lang_stats = compute_language_stats(repos)
    contrib = fetch_contributions(USERNAME)
    longest_streak, current_streak = compute_streaks(contrib["days"])

    return {
        "username": USERNAME,
        "repo_count": len(repos),
        "total_stars": sum(r["stargazers_count"] for r in repos),
        "followers": contrib["followers"],
        "total_contributions": contrib["total_contributions"],
        "longest_streak": longest_streak,
        "current_streak": current_streak,
        "weeks": contrib["weeks"],
        "language_percentages": lang_stats,
        "repos": repos,
        "featured_repos": pick_featured_repos(repos, count=2),
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d UTC"),
    }


# ---------- SVG HELPERS ----------

def card_defs(t: dict) -> str:
    return f"""
  <defs>
    <linearGradient id="cardBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t['bg1']}" />
      <stop offset="100%" stop-color="{t['bg2']}" />
    </linearGradient>
    <filter id="glow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="3" result="blur" />
      <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
    </filter>
  </defs>"""


def build_donut_svg(lang_bytes: dict, t: dict, cx: int, cy: int, radius: int = 24) -> str:
    total = sum(lang_bytes.values())
    if not total:
        return f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{t["divider"]}" stroke-width="6" />'

    circumference = 2 * math.pi * radius
    offset = 0.0
    segments = []
    for lang, count in sorted(lang_bytes.items(), key=lambda x: -x[1])[:4]:
        length = (count / total) * circumference
        color = LANG_COLORS.get(lang, DEFAULT_COLOR)
        segments.append(
            f'<circle class="donutSeg" style="--len:{circumference:.2f};--off:{-offset:.2f}" '
            f'cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{color}" '
            f'stroke-width="6" stroke-dasharray="{length:.2f} {circumference:.2f}" '
            f'stroke-dashoffset="{circumference:.2f}" transform="rotate(-90 {cx} {cy})" />'
        )
        offset += length
    return "".join(segments)


# ---------- SVG BUILDERS ----------

def build_header_svg(t: dict) -> str:
    return f"""<svg width="820" height="122" viewBox="0 0 820 122" xmlns="http://www.w3.org/2000/svg">
  <style>
    @keyframes driftA {{ 0%,100% {{ transform: translateX(0); }} 50% {{ transform: translateX(16px); }} }}
    @keyframes driftB {{ 0%,100% {{ transform: translateX(0); }} 50% {{ transform: translateX(-14px); }} }}
    @keyframes fadeUp {{ 0% {{ opacity: 0; transform: translateY(6px); }} 100% {{ opacity: 1; transform: translateY(0); }} }}
    @keyframes glowBreath {{ 0%,100% {{ opacity: 0.22; transform: scale(1); }} 50% {{ opacity: 0.5; transform: scale(1.06); }} }}
    @keyframes speck {{ 0%,100% {{ transform: translate(0,0); opacity: 0.35; }} 50% {{ transform: translate(5px,-7px); opacity: 0.85; }} }}
    .driftA {{ animation: driftA 9s ease-in-out infinite; }}
    .driftB {{ animation: driftB 11s ease-in-out infinite; }}
    .fadeUp {{ opacity: 0; animation: fadeUp 0.8s ease-out forwards; }}
    .glowBreath {{ transform-box: fill-box; transform-origin: center; animation: glowBreath 6s ease-in-out infinite; }}
    .speck {{ animation: speck 7s ease-in-out infinite; }}
  </style>
  {card_defs(t)}
  <rect x="1" y="1" width="818" height="120" rx="14" fill="url(#cardBg)" stroke="{t['border']}" stroke-width="1.2" />
  {'<ellipse class="glowBreath" cx="410" cy="61" rx="150" ry="40" fill="' + t['accent'] + '" opacity="0.2" filter="url(#glow)" />' if AMBIENT_MODE else ''}
  <path class="driftA" d="M 40 120 Q 220 82 410 106 T 780 90" fill="none" stroke="{t['accent']}" stroke-opacity="0.12" stroke-width="2" />
  <path class="driftB" d="M 20 26 Q 210 56 410 24 T 800 44" fill="none" stroke="{t['accent2']}" stroke-opacity="0.10" stroke-width="1.5" />
  {f'''<circle class="speck" style="animation-delay:0s" cx="90" cy="30" r="1.4" fill="{t['accent']}" opacity="0.5" />
  <circle class="speck" style="animation-delay:1.8s" cx="730" cy="24" r="1.1" fill="{t['accent2']}" opacity="0.5" />
  <circle class="speck" style="animation-delay:3.2s" cx="660" cy="100" r="1.3" fill="{t['accent']}" opacity="0.45" />
  <circle class="speck" style="animation-delay:4.6s" cx="110" cy="96" r="1.0" fill="{t['accent2']}" opacity="0.45" />''' if AMBIENT_MODE else ''}
  <text class="fadeUp" style="animation-delay:0.05s" x="410" y="46" text-anchor="middle" fill="{t['text']}" font-size="30" font-weight="700" letter-spacing="0.6" font-family="ui-sans-serif, system-ui, -apple-system, sans-serif">{esc(FULL_NAME)}</text>
  <text class="fadeUp" style="animation-delay:0.25s" x="410" y="72" text-anchor="middle" fill="{t['accent']}" font-size="11.5" letter-spacing="1.4" font-family="Courier New, Consolas, monospace">{esc(TAGLINE)}</text>
  <text class="fadeUp" style="animation-delay:0.45s" x="410" y="98" text-anchor="middle" fill="{t['text_dim']}" font-size="11" font-style="italic" font-family="Georgia, Cambria, Times New Roman, serif">“{esc(MOTTO)}”</text>
</svg>"""


def build_divider_svg(title: str, t: dict) -> str:
    return f"""<svg width="820" height="32" viewBox="0 0 820 32" xmlns="http://www.w3.org/2000/svg">
  <circle cx="8" cy="16" r="3" fill="{t['accent']}" />
  <text x="20" y="20" fill="{t['text_muted']}" font-size="10.5" font-weight="700" letter-spacing="2" font-family="Courier New, Consolas, monospace">{esc(title.upper())}</text>
  <line x1="{28 + len(title) * 8.6:.1f}" y1="16" x2="818" y2="16" stroke="{t['divider']}" stroke-width="1" />
</svg>"""


def build_galaxy_svg(data: dict, t: dict) -> str:
    top_langs = list(data["language_percentages"].items())[:4]
    arm_colors = [LANG_COLORS.get(lang, DEFAULT_COLOR) for lang, _ in top_langs] or [
        "#f97316", "#facc15", "#a855f7", "#3b82f6"
    ]

    width, height = 820, 380
    gx, gy = 528, 192
    tilt, rot = 0.48, -0.34
    cos_r, sin_r = math.cos(rot), math.sin(rot)

    def to_xy(radius: float, angle: float) -> tuple[float, float]:
        x = radius * math.cos(angle)
        y = radius * math.sin(angle) * tilt
        return gx + (x * cos_r - y * sin_r), gy + (x * sin_r + y * cos_r)

    rng = random.Random("repo-galaxy-v5")
    bg_stars, nebula_wisps, arm_stars, repo_nodes = [], [], [], []

    for idx in range(160):
        sx, sy = rng.uniform(12, width - 12), rng.uniform(12, height - 12)
        sr, op = rng.uniform(0.4, 1.15), rng.uniform(0.14, 0.52)
        sc = t["star_core"] if rng.random() > 0.2 else rng.choice(arm_colors)
        cls = f' class="tw{(idx % 3) + 1}"' if idx % 4 == 0 else ""
        bg_stars.append(f'<circle{cls} cx="{sx:.1f}" cy="{sy:.1f}" r="{sr:.2f}" fill="{sc}" opacity="{op:.2f}" />')

    num_arms = max(len(arm_colors), 4)
    for arm_idx in range(num_arms):
        base_angle = (2 * math.pi * arm_idx) / num_arms + 0.35
        color = arm_colors[arm_idx % len(arm_colors)]

        for step in range(14):
            u = 0.08 + (step / 14) * 0.85
            px, py = to_xy(18 + (u ** 0.92) * 235, base_angle + u * 3.35)
            nebula_wisps.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{12 + u * 22:.1f}" '
                f'fill="{color}" opacity="{0.075 * (1.0 - u * 0.55):.3f}" filter="url(#wispBlur)" />'
            )

        for i in range(210):
            u = rng.random() ** 0.78
            px, py = to_xy(10 + u * 255 + rng.gauss(0, 4 + u * 14), base_angle + u * 3.35 + rng.gauss(0, 0.14 + u * 0.24))
            if 12 < px < width - 12 and 12 < py < height - 12:
                if rng.random() > 0.94:
                    pr, op, fill, cls = rng.uniform(1.4, 2.2), rng.uniform(0.75, 0.98), t["star_core"], f' class="tw{(i % 3) + 1}"'
                else:
                    pr, op, fill, cls = rng.uniform(0.45, 1.45) * (1.15 - u * 0.35), rng.uniform(0.20, 0.82) * (1.05 - u * 0.42), color, ""
                arm_stars.append(f'<circle{cls} cx="{px:.1f}" cy="{py:.1f}" r="{pr:.2f}" fill="{fill}" opacity="{op:.2f}" />')

    for _ in range(110):
        px, py = to_xy(abs(rng.gauss(0, 22)), rng.uniform(0, 2 * math.pi))
        arm_stars.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{rng.uniform(0.45, 1.35):.2f}" fill="{t["star_core"]}" opacity="{rng.uniform(0.30, 0.88):.2f}" />'
        )

    repos = sorted(
        data["repos"],
        key=lambda r: (r["name"].lower() not in [p.lower() for p in PINNED_REPOS], -r["stargazers_count"], r["updated_at"]),
    )[:6]

    placed = []
    for idx, repo in enumerate(repos):
        arm_idx = idx % num_arms
        base_angle = (2 * math.pi * arm_idx) / num_arms + 0.35
        u = 0.28 + (idx // num_arms) * 0.28 + (0.06 if idx % 2 else -0.04)
        px, py = to_xy(min(195, 58 + u * 145), base_angle + u * 3.15)
        px, py = max(320, min(720, px)), max(56, min(height - 52, py))

        for lx, ly in placed:
            if abs(px - lx) < 95 and abs(py - ly) < 28:
                py = py + 30 if py < height - 90 else py - 30
        placed.append((px, py))

        override = REPO_OVERRIDES.get(repo["name"].lower(), {})
        color = LANG_COLORS.get(repo.get("language") or override.get("language"), DEFAULT_COLOR)
        label_color = t["labels"][idx % len(t["labels"])]
        star_r = min(5.0, 2.3 + repo["stargazers_count"] * 0.7)
        spark = star_r * 3.2
        label = repo["name"][:22]

        glint = (
            f'<path d="M {px:.1f} {py - spark:.1f} Q {px:.1f} {py:.1f} {px + spark:.1f} {py:.1f} '
            f'Q {px:.1f} {py:.1f} {px:.1f} {py + spark:.1f} Q {px:.1f} {py:.1f} {px - spark:.1f} {py:.1f} '
            f'Q {px:.1f} {py:.1f} {px:.1f} {py - spark:.1f} Z" fill="{t["star_core"]}" opacity="0.72" />'
        )
        repo_nodes.append(
            f'<circle class="pulse" cx="{px:.1f}" cy="{py:.1f}" r="{star_r * 3.2:.1f}" fill="{color}" opacity="0.24" filter="url(#glow)" />'
            f'{glint}<circle cx="{px:.1f}" cy="{py:.1f}" r="{star_r:.1f}" fill="{t["star_core"]}" />'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{star_r * 0.55:.1f}" fill="{color}" />'
        )

        if px >= gx + 10:
            text_x, anchor = px + star_r + 8, "start"
            dot_x = px + star_r + 14 + len(label) * 7.6
        else:
            text_x, anchor = px - star_r - 8, "end"
            dot_x = px - star_r - 14 - len(label) * 7.6

        repo_nodes.append(
            f'<text x="{text_x:.1f}" y="{py + 3.8:.1f}" text-anchor="{anchor}" '
            f'fill="{label_color}" font-weight="700" font-family="Courier New, Consolas, monospace" '
            f'font-size="11.5" letter-spacing="0.4">{esc(label)}</text>'
            f'<circle cx="{dot_x:.1f}" cy="{py + 0.5:.1f}" r="2.6" fill="{color}" />'
        )

    lang_rows = "".join(
        f'<circle cx="40" cy="{244.5 + idx * 21}" r="3.5" fill="{LANG_COLORS.get(lang, DEFAULT_COLOR)}" />'
        f'<text x="53" y="{248 + idx * 21}" fill="{t["text_body"]}" font-size="12" font-family="ui-sans-serif, system-ui, sans-serif">{esc(lang)}</text>'
        f'<text x="205" y="{248 + idx * 21}" text-anchor="end" fill="{t["text_muted"]}" font-size="11.5" font-family="Courier New, Consolas, monospace">{int(round(pct))}%</text>'
        for idx, (lang, pct) in enumerate(top_langs)
    )

    return f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">
  <style>
    @keyframes twinkle {{ 0%, 100% {{ opacity: 0.15; }} 50% {{ opacity: 0.9; }} }}
    @keyframes pulseGlow {{ 0%, 100% {{ opacity: 0.16; }} 50% {{ opacity: 0.42; }} }}
    @keyframes corePulse {{ 0%, 100% {{ opacity: 0.72; }} 50% {{ opacity: 1; }} }}
    .tw1 {{ animation: twinkle 3.2s ease-in-out infinite; }}
    .tw2 {{ animation: twinkle 4.5s ease-in-out 1.1s infinite; }}
    .tw3 {{ animation: twinkle 5.4s ease-in-out 2.3s infinite; }}
    .pulse {{ animation: pulseGlow 3.6s ease-in-out infinite; }}
    .core {{ animation: corePulse 5s ease-in-out infinite; }}
  </style>
  <defs>
    <filter id="glow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="4" result="blur" />
      <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
    </filter>
    <filter id="wispBlur" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="14" /></filter>
    <filter id="coreBlur" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="18" /></filter>
    <linearGradient id="spaceBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t['bg1']}" />
      <stop offset="100%" stop-color="{t['bg2']}" />
    </linearGradient>
    <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.45" />
      <stop offset="55%" stop-color="{t['accent2']}" stop-opacity="0.16" />
      <stop offset="100%" stop-color="{t['bg1']}" stop-opacity="0" />
    </radialGradient>
  </defs>

  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="url(#spaceBg)" stroke="{t['border']}" stroke-width="1.2" />
  {"".join(nebula_wisps)}
  <ellipse class="core" cx="{gx}" cy="{gy}" rx="68" ry="34" transform="rotate(-19 {gx} {gy})" fill="url(#coreGlow)" filter="url(#coreBlur)" />
  {"".join(bg_stars)}{"".join(arm_stars)}{"".join(repo_nodes)}

  <text x="36" y="54" fill="{t['text_dim']}" font-size="9.5" letter-spacing="1.8" font-family="Courier New, Consolas, monospace">REPO GALAXY</text>
  <text x="36" y="88" fill="{t['text']}" font-size="26" font-weight="700" font-family="ui-sans-serif, system-ui, -apple-system, sans-serif">@{esc(data["username"])}</text>
  <text x="36" y="112" fill="{t['text_muted']}" font-size="11.5" font-family="ui-sans-serif, system-ui, sans-serif">{data["total_stars"]} stars · {data["repo_count"]} repositories</text>
  <text x="36" y="132" fill="{t['text_dim']}" font-size="10.5" font-family="ui-sans-serif, system-ui, sans-serif">Each star is a repository, sized by its stars.</text>
  <text x="36" y="226" fill="{t['text_dim']}" font-size="9.5" letter-spacing="1.6" font-family="Courier New, Consolas, monospace">ARMS</text>
  {lang_rows}
  <text x="{width - 22}" y="{height - 16}" text-anchor="end" fill="{t['text_dim']}" font-size="9.5" font-family="Courier New, Consolas, monospace">github.com/{esc(data["username"])}</text>
</svg>"""


def build_single_project_svg(repo: dict, t: dict) -> str:
    override = REPO_OVERRIDES.get(repo["name"].lower(), {})
    lang = repo.get("language") or override.get("language") or "Mixed"
    lang_bytes = repo.get("language_bytes") or override.get("language_bytes") or {}
    color = LANG_COLORS.get(lang, DEFAULT_COLOR)
    total_bytes = sum(lang_bytes.values()) or 1
    top_pct = int(round((lang_bytes.get(lang, 0) / total_bytes) * 100)) if lang_bytes else 0

    badge = "PINNED" if repo["name"].lower() in [p.lower() for p in PINNED_REPOS] else "FEATURED"
    license_info = repo.get("license") or {}
    right_tag = (license_info.get("spdx_id") or "PUBLIC").upper()
    if right_tag == "NOASSERTION":
        right_tag = "PUBLIC"

    raw_desc = (repo.get("description") or override.get("description") or "No description provided.").strip()
    wrapped = textwrap.wrap(raw_desc, width=38)
    lines = wrapped[:2]
    if len(wrapped) > 2:
        lines[1] = lines[1][:35].rstrip() + "…"
    desc_svg = "".join(
        f'<text x="24" y="{76 + i * 16}" fill="{t["text_muted"]}" font-size="11.2" font-family="ui-sans-serif, system-ui, sans-serif">{esc(line)}</text>'
        for i, line in enumerate(lines)
    )

    topics = (repo.get("topics") or override.get("topics") or [])[:3]
    topic_svg, tx = [], 24
    for topic in topics:
        label = topic[:14]
        pill_w = len(label) * 6.4 + 16
        if tx + pill_w > 275:
            break
        topic_svg.append(
            f'<rect x="{tx:.1f}" y="116" width="{pill_w:.1f}" height="20" rx="10" fill="{t["surface"]}" stroke="{t["divider"]}" stroke-width="1" />'
            f'<text x="{tx + pill_w / 2:.1f}" y="129.5" text-anchor="middle" fill="{t["text_body"]}" font-size="9.5" font-family="Courier New, Consolas, monospace">{esc(label)}</text>'
        )
        tx += pill_w + 6

    donut = build_donut_svg(lang_bytes, t, cx=336, cy=78, radius=24)
    legend_svg = "".join(
        f'<circle cx="298" cy="{120.5 + i * 14}" r="2.8" fill="{LANG_COLORS.get(ln, DEFAULT_COLOR)}" />'
        f'<text x="306" y="{124 + i * 14}" fill="{t["text_body"]}" font-size="9.2" font-family="Courier New, Consolas, monospace">{esc(ln[:9])}</text>'
        f'<text x="378" y="{124 + i * 14}" text-anchor="end" fill="{t["text_dim"]}" font-size="9.2" font-family="Courier New, Consolas, monospace">{int(round((lb / total_bytes) * 100))}%</text>'
        for i, (ln, lb) in enumerate(sorted(lang_bytes.items(), key=lambda x: -x[1])[:3])
    )

    return f"""<svg width="400" height="198" viewBox="0 0 400 198" xmlns="http://www.w3.org/2000/svg">
  <style>
    @keyframes dotPulse {{ 0%, 100% {{ opacity: 0.45; }} 50% {{ opacity: 1; }} }} .liveDot {{ animation: dotPulse 3s ease-in-out infinite; }}
    @keyframes donutDraw {{ 0% {{ stroke-dashoffset: var(--len); }} 100% {{ stroke-dashoffset: var(--off); }} }}
    .donutSeg {{ animation: donutDraw 1s ease-out forwards; }}
  </style>
  {card_defs(t)}
  <rect x="1" y="1" width="398" height="196" rx="14" fill="url(#cardBg)" stroke="{t['border']}" stroke-width="1.2" />
  <circle class="liveDot" cx="28" cy="24" r="3" fill="{color}" filter="url(#glow)" />
  <text x="38" y="27.5" fill="{t['text_dim']}" font-size="9" letter-spacing="1.5" font-family="Courier New, Consolas, monospace">{badge}</text>
  <rect x="316" y="15" width="62" height="17" rx="8.5" fill="{t['surface']}" stroke="{t['divider']}" stroke-width="1" />
  <text x="347" y="26.5" text-anchor="middle" fill="{t['text_dim']}" font-size="8.2" letter-spacing="0.8" font-family="Courier New, Consolas, monospace">{esc(right_tag[:9])}</text>
  <text x="24" y="54" fill="{t['text']}" font-size="18" font-weight="700" font-family="Courier New, Consolas, monospace">{esc(repo["name"])}</text>
  {desc_svg}
  {"".join(topic_svg)}
  {donut}
  <text x="336" y="82" text-anchor="middle" fill="{t['text_body']}" font-size="10.5" font-weight="700" font-family="Courier New, Consolas, monospace">{top_pct}%</text>
  {legend_svg}
  <line x1="24" y1="158" x2="376" y2="158" stroke="{t['divider']}" stroke-width="1" />
  <circle cx="29" cy="176" r="3.5" fill="{color}" />
  <text x="39" y="179.5" fill="{t['text_body']}" font-size="10" font-family="Courier New, Consolas, monospace">{esc(lang)}</text>
  <text x="122" y="179.5" fill="{t['text_muted']}" font-size="10" font-family="Courier New, Consolas, monospace">★ {repo.get("stargazers_count", 0)}</text>
  <text x="166" y="179.5" fill="{t['text_muted']}" font-size="10" font-family="Courier New, Consolas, monospace">⑂ {repo.get("forks_count", 0)}</text>
  <text x="208" y="179.5" fill="{t['text_muted']}" font-size="10" font-family="Courier New, Consolas, monospace">! {repo.get("open_issues_count", 0)}</text>
  <text x="376" y="179.5" text-anchor="end" fill="{t['text_dim']}" font-size="9.5" font-family="Courier New, Consolas, monospace">Updated {esc(format_updated(repo.get("updated_at", "")))}</text>
</svg>"""


def build_activity_svg(data: dict, t: dict) -> str:
    weeks = data["weeks"][-52:]
    cell, gap = 11, 3
    start_x, start_y = 28, 66
    grid_svg = []

    for w_idx, week in enumerate(weeks):
        for d_idx, day in enumerate(week["contributionDays"]):
            cnt = day["contributionCount"]
            if cnt == 0:
                fill = t["heat"][0]
            elif cnt <= 2:
                fill = t["heat"][1]
            elif cnt <= 5:
                fill = t["heat"][2]
            elif cnt <= 9:
                fill = t["heat"][3]
            else:
                fill = t["heat"][4]
            x = start_x + w_idx * (cell + gap)
            y = start_y + d_idx * (cell + gap)
            delay = w_idx * 0.018
            grid_svg.append(
                f'<rect class="cellIn" style="animation-delay:{delay:.3f}s" x="{x}" y="{y}" '
                f'width="{cell}" height="{cell}" rx="2.5" fill="{fill}" />'
            )

    legend_x = 690
    legend_svg = "".join(
        f'<rect x="{legend_x + i * 14}" y="174" width="10" height="10" rx="2" fill="{c}" />'
        for i, c in enumerate(t["heat"])
    )

    return f"""<svg width="820" height="202" viewBox="0 0 820 202" xmlns="http://www.w3.org/2000/svg">
  <style>
    @keyframes cellIn {{ 0% {{ opacity: 0; transform: scale(0.3); }} 100% {{ opacity: 1; transform: scale(1); }} }}
    .cellIn {{ opacity: 0; transform-box: fill-box; transform-origin: center; animation: cellIn 0.45s ease-out forwards; }}
  </style>
  {card_defs(t)}
  <rect x="1" y="1" width="818" height="200" rx="14" fill="url(#cardBg)" stroke="{t['border']}" stroke-width="1.2" />
  <text x="28" y="34" fill="{t['text']}" font-size="14" font-weight="700" font-family="Courier New, Consolas, monospace">{data["total_contributions"]} contributions in the last year</text>
  <text x="792" y="34" text-anchor="end" fill="{t['text_muted']}" font-size="11" font-family="Courier New, Consolas, monospace">Active: {data["current_streak"]}d  •  Longest: {data["longest_streak"]}d  •  Followers: {data["followers"]}</text>
  <line x1="28" y1="48" x2="792" y2="48" stroke="{t['divider']}" stroke-width="1" />
  {"".join(grid_svg)}
  <text x="680" y="182.5" text-anchor="end" fill="{t['text_dim']}" font-size="9" font-family="Courier New, Consolas, monospace">Less</text>
  {legend_svg}
  <text x="765" y="182.5" fill="{t['text_dim']}" font-size="9" font-family="Courier New, Consolas, monospace">More</text>
</svg>"""


def build_stack_svg(data: dict, t: dict) -> str:
    langs = list(data["language_percentages"].items())[:6]
    height = max(92, 58 + len(langs) * 34)
    track_w, segments = 560, 28
    seg_w = (track_w - (segments - 1) * 3) / segments
    rows = []

    for idx, (lang, pct) in enumerate(langs):
        y = 48 + idx * 34
        color = LANG_COLORS.get(lang, DEFAULT_COLOR)
        filled = max(1, int(round((pct / 100) * segments)))
        delay = idx * 0.12
        bar_rects = "".join(
            f'<rect class="seg" style="animation-delay:{delay + s * 0.012:.3f}s" '
            f'x="{165 + s * (seg_w + 3):.1f}" y="{y + 2}" width="{seg_w:.1f}" height="12" rx="2.5" '
            f'fill="{color if s < filled else t["surface"]}" />'
            for s in range(segments)
        )
        rows.append(
            f'<text class="rowFade" style="animation-delay:{delay:.3f}s" x="30" y="{y + 12}" fill="{t["text_body"]}" font-size="11.5" font-family="Courier New, Consolas, monospace">{esc(lang)}</text>'
            f'{bar_rects}'
            f'<text class="rowFade" style="animation-delay:{delay:.3f}s" x="790" y="{y + 12}" text-anchor="end" fill="{t["text_muted"]}" font-size="11.5" font-family="Courier New, Consolas, monospace">{pct}%</text>'
        )

    return f"""<svg width="820" height="{height}" viewBox="0 0 820 {height}" xmlns="http://www.w3.org/2000/svg">
  <style>
    @keyframes segIn {{ 0% {{ opacity: 0; transform: scaleX(0); }} 100% {{ opacity: 1; transform: scaleX(1); }} }}
    @keyframes rowIn {{ 0% {{ opacity: 0; transform: translateX(-4px); }} 100% {{ opacity: 1; transform: translateX(0); }} }}
    .seg {{ opacity: 0; transform-box: fill-box; transform-origin: left; animation: segIn 0.4s ease-out forwards; }}
    .rowFade {{ opacity: 0; animation: rowIn 0.5s ease-out forwards; }}
  </style>
  {card_defs(t)}
  <rect x="1" y="1" width="818" height="{height - 2}" rx="14" fill="url(#cardBg)" stroke="{t['border']}" stroke-width="1.2" />
  <text x="30" y="30" fill="{t['text_dim']}" font-size="9.5" letter-spacing="1.6" font-family="Courier New, Consolas, monospace">LANGUAGE STACK</text>
  {"".join(rows)}
</svg>"""


def build_tools_svg(t: dict) -> str:
    pills, x = [], 20
    for tool in EXTRA_TOOLS:
        w = len(tool) * 7.6 + 26
        pills.append(
            f'<rect x="{x:.1f}" y="12" width="{w:.1f}" height="28" rx="14" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1" />'
            f'<text x="{x + w / 2:.1f}" y="30" text-anchor="middle" fill="{t["text_body"]}" font-size="10.5" font-family="Courier New, Consolas, monospace">{esc(tool)}</text>'
        )
        x += w + 10
    total_w = max(820, int(x + 10))
    return f"""<svg width="{total_w}" height="52" viewBox="0 0 {total_w} 52" xmlns="http://www.w3.org/2000/svg">
  {"".join(pills)}
</svg>"""


def build_transmission_pill(label: str, value: str, dot_color: str, t: dict, width: int = 240) -> str:
    return f"""<svg width="{width}" height="56" viewBox="0 0 {width} 56" xmlns="http://www.w3.org/2000/svg">
  <style>@keyframes pilseBeat {{ 0%,100% {{ opacity: 0.55; transform: scale(0.85); }} 50% {{ opacity: 1; transform: scale(1.15); }} }} .pilseBeat {{ transform-box: fill-box; transform-origin: center; animation: pilseBeat 2.4s ease-in-out infinite; }}</style>
  {card_defs(t)}
  <rect x="1" y="1" width="{width - 2}" height="54" rx="27" fill="url(#cardBg)" stroke="{t['border']}" stroke-width="1.2" />
  <circle class="pilseBeat" cx="28" cy="28" r="4.5" fill="{dot_color}" filter="url(#glow)" />
  <text x="44" y="23" fill="{t['text_dim']}" font-size="8.5" letter-spacing="1.2" font-family="Courier New, Consolas, monospace">{esc(label)}</text>
  <text x="44" y="39" fill="{t['text_body']}" font-size="11.2" font-family="Courier New, Consolas, monospace">{esc(value)}</text>
</svg>"""


def build_footer_svg(data: dict, t: dict) -> str:
    return f"""<svg width="820" height="40" viewBox="0 0 820 40" xmlns="http://www.w3.org/2000/svg">
  <style>@keyframes beat {{ 0%, 100% {{ opacity: 0.4; }} 50% {{ opacity: 1; }} }} .beat {{ animation: beat 2.6s ease-in-out infinite; }}</style>
  <line x1="2" y1="8" x2="818" y2="8" stroke="{t['divider']}" stroke-width="1" />
  <circle class="beat" cx="28" cy="26" r="3.2" fill="{t['accent']}" />
  <text x="40" y="29.5" fill="{t['text_dim']}" font-size="9.5" font-family="Courier New, Consolas, monospace">Automated via GitHub Actions  •  Last synced: {esc(data["updated_utc"])}</text>
  <text x="802" y="29.5" text-anchor="end" fill="{t['text_dim']}" font-size="9.5" font-family="Courier New, Consolas, monospace">@{esc(data["username"])}</text>
</svg>"""


if __name__ == "__main__":
    os.makedirs("assets", exist_ok=True)
    data = collect_profile_data()

    for theme_name, theme in THEMES.items():
        suffix = "" if theme_name == "dark" else "-light"
        outputs = {
            f"assets/header{suffix}.svg": build_header_svg(theme),
            f"assets/divider-projects{suffix}.svg": build_divider_svg("Brightest stars", theme),
            f"assets/divider-activity{suffix}.svg": build_divider_svg("Contribution orbit", theme),
            f"assets/divider-elements{suffix}.svg": build_divider_svg("Elements", theme),
            f"assets/divider-transmission{suffix}.svg": build_divider_svg("Transmission", theme),
            f"assets/galaxy{suffix}.svg": build_galaxy_svg(data, theme),
            f"assets/activity{suffix}.svg": build_activity_svg(data, theme),
            f"assets/stack{suffix}.svg": build_stack_svg(data, theme),
            f"assets/tools{suffix}.svg": build_tools_svg(theme),
            f"assets/contact-github{suffix}.svg": build_transmission_pill("GITHUB", f"@{data['username']}", theme["accent"], theme, 240),
            f"assets/contact-linkedin{suffix}.svg": build_transmission_pill("LINKEDIN", f"in/{data['username']}", theme["accent2"], theme, 240),
            f"assets/contact-email{suffix}.svg": build_transmission_pill("EMAIL", EMAIL, "#f97316", theme, 290),
            f"assets/footer{suffix}.svg": build_footer_svg(data, theme),
        }
        for idx, repo in enumerate(data["featured_repos"], start=1):
            outputs[f"assets/project-{idx}{suffix}.svg"] = build_single_project_svg(repo, theme)

        for path, content in outputs.items():
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Wrote {path}")