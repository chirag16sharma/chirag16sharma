import html
import math
import os
import random
from datetime import datetime, timezone
import requests
import textwrap

USERNAME = "chirag16sharma"
LINKEDIN_URL = "https://www.linkedin.com/in/chirag16sharma"
EMAIL = "chirag1616sharma@gmail.com"
PINNED_REPOS = ["AEGIS", "AstraOps"]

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
    "Shell": "#4ade80",
}
DEFAULT_COLOR = "#94a3b8"


def esc(text: str) -> str:
    return html.escape(str(text or ""))


def truncate(text: str, limit: int = 44) -> str:
    text = (text or "No description provided.").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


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

    fallback = sorted(
        repos,
        key=lambda r: (r["stargazers_count"], r["updated_at"]),
        reverse=True,
    )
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
        "language_percentages": lang_stats,
        "repos": repos,
        "featured_repos": pick_featured_repos(repos, count=2),
        "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d UTC"),
    }


# ---------- SVG HELPERS ----------

def shared_defs() -> str:
    return """
  <defs>
    <filter id="glow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="3.5" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#050814" />
      <stop offset="100%" stop-color="#0c1224" />
    </linearGradient>
    <linearGradient id="border" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.65" />
      <stop offset="100%" stop-color="#a855f7" stop-opacity="0.65" />
    </linearGradient>
  </defs>"""


def build_donut_svg(lang_bytes: dict, cx: int, cy: int, radius: int = 22) -> str:
    total = sum(lang_bytes.values())
    if not total:
        return f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="#1e293b" stroke-width="6" />'

    circumference = 2 * math.pi * radius
    offset = 0.0
    segments = []
    for lang, count in sorted(lang_bytes.items(), key=lambda x: -x[1])[:4]:
        length = (count / total) * circumference
        color = LANG_COLORS.get(lang, DEFAULT_COLOR)
        segments.append(
            f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{color}" '
            f'stroke-width="6" stroke-dasharray="{length:.2f} {circumference:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})" />'
        )
        offset += length
    return "".join(segments)


# ---------- SVG BUILDERS ----------

def build_galaxy_svg(data: dict) -> str:
    top_langs = list(data["language_percentages"].items())[:4]
    arm_colors = [LANG_COLORS.get(lang, DEFAULT_COLOR) for lang, _ in top_langs] or [
        "#f97316", "#facc15", "#a855f7", "#3b82f6"
    ]

    width, height = 820, 380
    gx, gy = 528, 192
    tilt = 0.48
    rot = -0.34
    cos_r, sin_r = math.cos(rot), math.sin(rot)

    def to_xy(radius: float, angle: float) -> tuple[float, float]:
        x = radius * math.cos(angle)
        y = radius * math.sin(angle) * tilt
        return gx + (x * cos_r - y * sin_r), gy + (x * sin_r + y * cos_r)

    rng = random.Random("repo-galaxy-v4")
    bg_stars, nebula_wisps, arm_stars, repo_nodes = [], [], [], []

    # 1. Background starfield (with staggered twinkle classes)
    for idx in range(160):
        sx = rng.uniform(12, width - 12)
        sy = rng.uniform(12, height - 12)
        sr = rng.uniform(0.4, 1.15)
        op = rng.uniform(0.14, 0.52)
        sc = "#e2e8f0" if rng.random() > 0.2 else rng.choice(arm_colors)
        twinkle_cls = f' class="tw{(idx % 3) + 1}"' if idx % 4 == 0 else ""
        bg_stars.append(
            f'<circle{twinkle_cls} cx="{sx:.1f}" cy="{sy:.1f}" r="{sr:.2f}" fill="{sc}" opacity="{op:.2f}" />'
        )

    # 2. Spiral arms with nebula wisps + star dust
    num_arms = max(len(arm_colors), 4)
    for arm_idx in range(num_arms):
        base_angle = (2 * math.pi * arm_idx) / num_arms + 0.35
        color = arm_colors[arm_idx % len(arm_colors)]

        for step in range(14):
            t = 0.08 + (step / 14) * 0.85
            radius = 18 + (t ** 0.92) * 235
            angle = base_angle + t * 3.35
            px, py = to_xy(radius, angle)
            nebula_wisps.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{12 + t * 22:.1f}" '
                f'fill="{color}" opacity="{0.075 * (1.0 - t * 0.55):.3f}" filter="url(#wispBlur)" />'
            )

        for i in range(210):
            t = rng.random() ** 0.78
            radius = 10 + t * 255
            angle = base_angle + t * 3.35 + rng.gauss(0, 0.14 + t * 0.24)
            px, py = to_xy(radius + rng.gauss(0, 4 + t * 14), angle)
            if 12 < px < width - 12 and 12 < py < height - 12:
                if rng.random() > 0.94:
                    pr, op, fill = rng.uniform(1.4, 2.2), rng.uniform(0.75, 0.98), "#ffffff"
                    cls = f' class="tw{(i % 3) + 1}"'
                else:
                    pr = rng.uniform(0.45, 1.45) * (1.15 - t * 0.35)
                    op = rng.uniform(0.20, 0.82) * (1.05 - t * 0.42)
                    fill = color
                    cls = ""
                arm_stars.append(
                    f'<circle{cls} cx="{px:.1f}" cy="{py:.1f}" r="{pr:.2f}" fill="{fill}" opacity="{op:.2f}" />'
                )

    # 3. Inner luminous bulge
    for _ in range(110):
        px, py = to_xy(abs(rng.gauss(0, 22)), rng.uniform(0, 2 * math.pi))
        arm_stars.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{rng.uniform(0.45, 1.35):.2f}" '
            f'fill="#f1f5f9" opacity="{rng.uniform(0.30, 0.88):.2f}" />'
        )

    # 4. Featured repo nodes with pulsing halo, 4-point sparkle, and distinct label colors
    repos = sorted(
        data["repos"],
        key=lambda r: (r["name"] not in PINNED_REPOS, -r["stargazers_count"], r["updated_at"]),
    )[:6]

    label_palette = ["#38bdf8", "#f97316", "#a855f7", "#4ade80", "#facc15", "#f472b6"]
    placed = []
    for idx, repo in enumerate(repos):
        arm_idx = idx % num_arms
        base_angle = (2 * math.pi * arm_idx) / num_arms + 0.35
        t = 0.28 + (idx // num_arms) * 0.28 + (0.06 if idx % 2 else -0.04)
        px, py = to_xy(min(195, 58 + t * 145), base_angle + t * 3.15)
        px = max(320, min(720, px))
        py = max(56, min(height - 52, py))

        for lx, ly in placed:
            if abs(px - lx) < 95 and abs(py - ly) < 28:
                py = py + 30 if py < height - 90 else py - 30
        placed.append((px, py))

        color = LANG_COLORS.get(repo.get("language"), DEFAULT_COLOR)
        label_color = label_palette[idx % len(label_palette)]
        star_r = min(5.0, 2.3 + repo["stargazers_count"] * 0.7)
        spark = star_r * 3.2
        label = repo["name"][:22]

        glint = (
            f'<path d="M {px:.1f} {py - spark:.1f} '
            f'Q {px:.1f} {py:.1f} {px + spark:.1f} {py:.1f} '
            f'Q {px:.1f} {py:.1f} {px:.1f} {py + spark:.1f} '
            f'Q {px:.1f} {py:.1f} {px - spark:.1f} {py:.1f} '
            f'Q {px:.1f} {py:.1f} {px:.1f} {py - spark:.1f} Z" '
            f'fill="#ffffff" opacity="0.72" />'
        )

        repo_nodes.append(
            f'<circle class="pulse" cx="{px:.1f}" cy="{py:.1f}" r="{star_r * 3.2:.1f}" '
            f'fill="{color}" opacity="0.24" filter="url(#glow)" />'
            f'{glint}'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{star_r:.1f}" fill="#ffffff" />'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{star_r * 0.55:.1f}" fill="{color}" />'
        )

        if px >= gx + 10:
            text_x, anchor = px + star_r + 8, "start"
            dot_x = px + star_r + 12 + len(label) * 6.0
        else:
            text_x, anchor = px - star_r - 8, "end"
            dot_x = px - star_r - 12 - len(label) * 6.0

        repo_nodes.append(
            f'<text x="{text_x:.1f}" y="{py + 3.8:.1f}" text-anchor="{anchor}" '
            f'fill="{label_color}" font-weight="600" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" '
            f'font-size="10.5" letter-spacing="0.3">{esc(label)}</text>'
            f'<circle cx="{dot_x:.1f}" cy="{py + 0.5:.1f}" r="2.6" fill="{color}" />'
        )

    lang_rows = []
    for idx, (lang, pct) in enumerate(top_langs):
        color = LANG_COLORS.get(lang, DEFAULT_COLOR)
        y = 248 + idx * 21
        lang_rows.append(
            f'<circle cx="40" cy="{y - 3.5}" r="3.5" fill="{color}" />'
            f'<text x="53" y="{y}" fill="#e2e8f0" font-size="12" font-family="ui-sans-serif, system-ui, sans-serif">{esc(lang)}</text>'
            f'<text x="205" y="{y}" text-anchor="end" fill="#94a3b8" font-size="11.5" font-family="monospace">{int(round(pct))}%</text>'
        )

    return f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">
  <style>
    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.15; }}
      50% {{ opacity: 0.9; }}
    }}
    @keyframes pulseGlow {{
      0%, 100% {{ opacity: 0.16; }}
      50% {{ opacity: 0.42; }}
    }}
    @keyframes corePulse {{
      0%, 100% {{ opacity: 0.72; }}
      50% {{ opacity: 1; }}
    }}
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
    <filter id="wispBlur" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="14" />
    </filter>
    <filter id="coreBlur" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="18" />
    </filter>
    <linearGradient id="spaceBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#050814" />
      <stop offset="50%" stop-color="#090e1d" />
      <stop offset="100%" stop-color="#060916" />
    </linearGradient>
    <radialGradient id="outerHaze" cx="64%" cy="51%" r="38%">
      <stop offset="0%" stop-color="#6366f1" stop-opacity="0.16" />
      <stop offset="55%" stop-color="#3b82f6" stop-opacity="0.06" />
      <stop offset="100%" stop-color="#050814" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.58" />
      <stop offset="28%" stop-color="#cbd5e1" stop-opacity="0.22" />
      <stop offset="65%" stop-color="#8b5cf6" stop-opacity="0.08" />
      <stop offset="100%" stop-color="#050814" stop-opacity="0" />
    </radialGradient>
  </defs>

  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="url(#spaceBg)" stroke="#232d45" stroke-width="1.2" />
  <rect x="2" y="2" width="{width - 4}" height="{height - 4}" rx="13" fill="url(#outerHaze)" />

  {"".join(nebula_wisps)}
  <ellipse class="core" cx="{gx}" cy="{gy}" rx="68" ry="34" transform="rotate(-19 {gx} {gy})" fill="url(#coreGlow)" filter="url(#coreBlur)" />

  {"".join(bg_stars)}
  {"".join(arm_stars)}
  {"".join(repo_nodes)}

  <text x="36" y="54" fill="#64748b" font-size="9.5" letter-spacing="1.8" font-family="monospace">REPO GALAXY</text>
  <text x="36" y="88" fill="#ffffff" font-size="26" font-weight="700" font-family="ui-sans-serif, system-ui, -apple-system, sans-serif">@{esc(data["username"])}</text>
  <text x="36" y="112" fill="#94a3b8" font-size="11.5" font-family="ui-sans-serif, system-ui, sans-serif">{data["total_stars"]} stars · {data["repo_count"]} repositories</text>
  <text x="36" y="132" fill="#64748b" font-size="10.5" font-family="ui-sans-serif, system-ui, sans-serif">Each star is a repository, sized by its stars.</text>

  <text x="36" y="226" fill="#64748b" font-size="9.5" letter-spacing="1.6" font-family="monospace">ARMS</text>
  {"".join(lang_rows)}

  <text x="{width - 22}" y="{height - 16}" text-anchor="end" fill="#475569" font-size="9.5" font-family="monospace">github.com/{esc(data["username"])}</text>
</svg>"""

def format_updated(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y")
    except Exception:
        return "Recently"


def build_single_project_svg(repo: dict) -> str:
    lang = repo.get("language") or "Mixed"
    color = LANG_COLORS.get(lang, DEFAULT_COLOR)
    lang_bytes = repo.get("language_bytes", {})
    total_bytes = sum(lang_bytes.values()) or 1
    top_pct = int(round((lang_bytes.get(lang, 0) / total_bytes) * 100)) if lang_bytes else 0

    badge = "PINNED" if repo["name"].lower() in [p.lower() for p in PINNED_REPOS] else "FEATURED"
    license_info = repo.get("license") or {}
    right_tag = (license_info.get("spdx_id") or "PUBLIC").upper()
    if right_tag == "NOASSERTION":
        right_tag = "PUBLIC"

    # Two-line wrapped description
    raw_desc = (repo.get("description") or "No description provided.").strip()
    lines = textwrap.wrap(raw_desc, width=38)[:2]
    if len(textwrap.wrap(raw_desc, width=38)) > 2:
        lines[1] = lines[1][:35].rstrip() + "…"
    desc_svg = "".join(
        f'<text x="24" y="{76 + i * 16}" fill="#94a3b8" font-size="11.2" '
        f'font-family="ui-sans-serif, system-ui, sans-serif">{esc(line)}</text>'
        for i, line in enumerate(lines)
    )

    # Up to 3 topic pills
    topics = (repo.get("topics") or [])[:3]
    topic_svg = []
    tx = 24
    for topic in topics:
        label = topic[:14]
        pill_w = len(label) * 6.4 + 16
        if tx + pill_w > 275:
            break
        topic_svg.append(
            f'<rect x="{tx:.1f}" y="116" width="{pill_w:.1f}" height="20" rx="10" '
            f'fill="#0f172a" stroke="#1e293b" stroke-width="1" />'
            f'<text x="{tx + pill_w / 2:.1f}" y="129.5" text-anchor="middle" '
            f'fill="#cbd5e1" font-size="9.5" font-family="Courier New, Consolas, monospace">{esc(label)}</text>'
        )
        tx += pill_w + 6

    # Mini donut + top 3 language legend on the right
    donut = build_donut_svg(lang_bytes, cx=336, cy=78, radius=24)
    top_3 = sorted(lang_bytes.items(), key=lambda x: -x[1])[:3]
    legend_svg = []
    for i, (l_name, l_bytes) in enumerate(top_3):
        l_pct = int(round((l_bytes / total_bytes) * 100))
        l_color = LANG_COLORS.get(l_name, DEFAULT_COLOR)
        ly = 124 + i * 14
        legend_svg.append(
            f'<circle cx="298" cy="{ly - 3.5}" r="2.8" fill="{l_color}" />'
            f'<text x="306" y="{ly}" fill="#cbd5e1" font-size="9.2" font-family="Courier New, Consolas, monospace">{esc(l_name[:9])}</text>'
            f'<text x="378" y="{ly}" text-anchor="end" fill="#64748b" font-size="9.2" font-family="Courier New, Consolas, monospace">{l_pct}%</text>'
        )

    stars = repo.get("stargazers_count", 0)
    forks = repo.get("forks_count", 0)
    issues = repo.get("open_issues_count", 0)
    updated = format_updated(repo.get("updated_at", ""))

    return f"""<svg width="400" height="198" viewBox="0 0 400 198" xmlns="http://www.w3.org/2000/svg">
  <style>
    @keyframes dotPulse {{
      0%, 100% {{ opacity: 0.45; }}
      50% {{ opacity: 1; }}
    }}
    .liveDot {{ animation: dotPulse 3s ease-in-out infinite; }}
  </style>
  <defs>
    <linearGradient id="cardBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#050814" />
      <stop offset="100%" stop-color="#090e1d" />
    </linearGradient>
    <filter id="dotGlow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="2.5" result="blur" />
      <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
    </filter>
  </defs>

  <!-- Card shell -->
  <rect x="1" y="1" width="398" height="196" rx="14" fill="url(#cardBg)" stroke="#232d45" stroke-width="1.2" />

  <!-- Header row -->
  <circle class="liveDot" cx="28" cy="24" r="3" fill="{color}" filter="url(#dotGlow)" />
  <text x="38" y="27.5" fill="#64748b" font-size="9" letter-spacing="1.5" font-family="Courier New, Consolas, monospace">{badge}</text>
  <rect x="316" y="15" width="62" height="17" rx="8.5" fill="#0f172a" stroke="#1e293b" stroke-width="1" />
  <text x="347" y="26.5" text-anchor="middle" fill="#64748b" font-size="8.2" letter-spacing="0.8" font-family="Courier New, Consolas, monospace">{esc(right_tag[:9])}</text>

  <!-- Repo title & wrapped description -->
  <text x="24" y="54" fill="#ffffff" font-size="18" font-weight="700" font-family="Courier New, Consolas, monospace">{esc(repo["name"])}</text>
  {desc_svg}

  <!-- Topic pills -->
  {"".join(topic_svg)}

  <!-- Right-side donut & language breakdown -->
  {donut}
  <text x="336" y="82" text-anchor="middle" fill="#e2e8f0" font-size="10.5" font-weight="700" font-family="Courier New, Consolas, monospace">{top_pct}%</text>
  {"".join(legend_svg)}

  <!-- Divider & footer stats -->
  <line x1="24" y1="158" x2="376" y2="158" stroke="#1e293b" stroke-width="1" />
  <circle cx="29" cy="176" r="3.5" fill="{color}" />
  <text x="39" y="179.5" fill="#e2e8f0" font-size="10" font-family="Courier New, Consolas, monospace">{esc(lang)}</text>
  <text x="122" y="179.5" fill="#94a3b8" font-size="10" font-family="Courier New, Consolas, monospace">★ {stars}</text>
  <text x="166" y="179.5" fill="#94a3b8" font-size="10" font-family="Courier New, Consolas, monospace">⑂ {forks}</text>
  <text x="208" y="179.5" fill="#94a3b8" font-size="10" font-family="Courier New, Consolas, monospace">! {issues}</text>
  <text x="376" y="179.5" text-anchor="end" fill="#64748b" font-size="9.5" font-family="Courier New, Consolas, monospace">Updated {esc(updated)}</text>
</svg>"""



def build_stack_svg(data: dict) -> str:
    langs = list(data["language_percentages"].items())[:6]
    height = max(90, 56 + len(langs) * 34)
    bars_svg = []
    track_w = 560

    for idx, (lang, pct) in enumerate(langs):
        y = 48 + idx * 34
        color = LANG_COLORS.get(lang, DEFAULT_COLOR)
        fill_w = max(4, (pct / 100) * track_w)
        bars_svg.append(
            f'<text x="32" y="{y + 13}" fill="#e2e8f0" font-size="12" font-family="monospace">{esc(lang)}</text>'
            f'<rect x="165" y="{y + 2}" width="{track_w}" height="12" rx="6" fill="#1e293b" />'
            f'<rect x="165" y="{y + 2}" width="{fill_w:.1f}" height="12" rx="6" fill="{color}" />'
            f'<text x="788" y="{y + 13}" text-anchor="end" fill="#94a3b8" font-size="12" font-family="monospace">{pct}%</text>'
        )

    return f"""<svg width="820" height="{height}" viewBox="0 0 820 {height}" xmlns="http://www.w3.org/2000/svg">
  {shared_defs()}
  <rect x="1.5" y="1.5" width="817" height="{height - 3}" rx="14" fill="url(#bg)" stroke="url(#border)" stroke-width="1.3" />
  <text x="32" y="30" fill="#38bdf8" font-size="10" letter-spacing="1.5" font-family="monospace">LANGUAGE STACK</text>
  {"".join(bars_svg)}
</svg>"""


def build_transmission_pill(label: str, value: str, dot_color: str, width: int = 260) -> str:
    return f"""<svg width="{width}" height="56" viewBox="0 0 {width} 56" xmlns="http://www.w3.org/2000/svg">
  {shared_defs()}
  <rect x="1.5" y="1.5" width="{width - 3}" height="53" rx="26" fill="url(#bg)" stroke="url(#border)" stroke-width="1.2" />
  <circle cx="28" cy="28" r="5" fill="{dot_color}" filter="url(#glow)" />
  <text x="44" y="23" fill="#64748b" font-size="8.5" letter-spacing="1.2" font-family="monospace">{esc(label)}</text>
  <text x="44" y="39" fill="#e2e8f0" font-size="11.5" font-family="monospace">{esc(value)}</text>
</svg>"""


if __name__ == "__main__":
    os.makedirs("assets", exist_ok=True)
    data = collect_profile_data()

    outputs = {
        "assets/galaxy.svg": build_galaxy_svg(data),
        "assets/stack.svg": build_stack_svg(data),
        "assets/contact-github.svg": build_transmission_pill("GITHUB", f"@{data['username']}", "#38bdf8", 240),
        "assets/contact-linkedin.svg": build_transmission_pill("LINKEDIN", f"in/{data['username']}", "#a855f7", 240),
        "assets/contact-email.svg": build_transmission_pill("EMAIL", EMAIL, "#f97316", 290),
    }

    for idx, repo in enumerate(data["featured_repos"], start=1):
        outputs[f"assets/project-{idx}.svg"] = build_single_project_svg(repo)

    for path, content in outputs.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Wrote {path}")