import os
import json
import requests
import html
import math
import random

USERNAME = "chirag16sharma"
TOKEN = os.getenv("GITHUB_TOKEN")

HEADERS = {
    "Accept": "application/vnd.github+json",
    "Authorization": f"Bearer {TOKEN}" if TOKEN else "",
}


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
        repo["language_bytes"] = repo_langs  # Saved for projects.svg donut charts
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


def truncate(text: str, limit: int = 58) -> str:
    text = (text or "No description provided.").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def shared_defs() -> str:
    return """
  <defs>
    <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="3" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0b1020" />
      <stop offset="100%" stop-color="#11162b" />
    </linearGradient>
    <linearGradient id="border" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.7" />
      <stop offset="100%" stop-color="#a855f7" stop-opacity="0.7" />
    </linearGradient>
  </defs>"""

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
        rx = x * cos_r - y * sin_r
        ry = x * sin_r + y * cos_r
        return gx + rx, gy + ry

    rng = random.Random("repo-galaxy-v3")
    bg_stars = []
    nebula_wisps = []
    arm_stars = []
    repo_nodes = []

    # 1. Deep-space background starfield (subtle, uneven distribution)
    for _ in range(160):
        sx = rng.uniform(12, width - 12)
        sy = rng.uniform(12, height - 12)
        sr = rng.uniform(0.4, 1.15)
        op = rng.uniform(0.10, 0.50)
        sc = "#e2e8f0" if rng.random() > 0.2 else rng.choice(arm_colors)
        bg_stars.append(
            f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sr:.2f}" fill="{sc}" opacity="{op:.2f}" />'
        )

    # 2. Logarithmic-style spiral arms with soft nebula wisps + star clusters
    num_arms = max(len(arm_colors), 4)
    for arm_idx in range(num_arms):
        base_angle = (2 * math.pi * arm_idx) / num_arms + 0.35
        color = arm_colors[arm_idx % len(arm_colors)]

        # Soft glowing nebula trail along each arm
        for step in range(14):
            t = 0.08 + (step / 14) * 0.85
            radius = 18 + (t ** 0.92) * 235
            angle = base_angle + t * 3.35
            px, py = to_xy(radius, angle)
            wisp_r = 12 + t * 22
            wisp_op = 0.075 * (1.0 - t * 0.55)
            nebula_wisps.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{wisp_r:.1f}" '
                f'fill="{color}" opacity="{wisp_op:.3f}" filter="url(#wispBlur)" />'
            )

        # Star dust particles clustered organically along each arm
        for i in range(210):
            t = rng.random() ** 0.78
            radius = 10 + t * 255
            # Tighter near center, wider scatter toward the outer edge
            angle_jitter = rng.gauss(0, 0.14 + t * 0.24)
            rad_jitter = rng.gauss(0, 4 + t * 14)
            angle = base_angle + t * 3.35 + angle_jitter
            px, py = to_xy(radius + rad_jitter, angle)

            if 12 < px < width - 12 and 12 < py < height - 12:
                # Occasional bright pinpoint star mixed with fine dust
                if rng.random() > 0.94:
                    pr = rng.uniform(1.4, 2.2)
                    op = rng.uniform(0.75, 0.98)
                    fill = "#ffffff"
                else:
                    pr = rng.uniform(0.45, 1.45) * (1.15 - t * 0.35)
                    op = rng.uniform(0.20, 0.82) * (1.05 - t * 0.42)
                    fill = color
                arm_stars.append(
                    f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{pr:.2f}" fill="{fill}" opacity="{op:.2f}" />'
                )

    # 3. Dense luminous inner bulge (tiny pinpoint stars around the core)
    for _ in range(110):
        r = abs(rng.gauss(0, 22))
        a = rng.uniform(0, 2 * math.pi)
        px, py = to_xy(r, a)
        pr = rng.uniform(0.45, 1.35)
        op = rng.uniform(0.30, 0.88)
        arm_stars.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{pr:.2f}" fill="#f1f5f9" opacity="{op:.2f}" />'
        )

    # 4. Featured repository stars with 4-point sparkle + inline language dot
    repos = sorted(
        data["repos"],
        key=lambda r: (r["stargazers_count"], r["updated_at"]),
        reverse=True,
    )[:6]

    placed = []
    for idx, repo in enumerate(repos):
        arm_idx = idx % num_arms
        base_angle = (2 * math.pi * arm_idx) / num_arms + 0.35
        t = 0.28 + (idx // num_arms) * 0.28 + (0.06 if idx % 2 else -0.04)
        radius = min(195, 58 + t * 145)
        angle = base_angle + t * 3.15
        px, py = to_xy(radius, angle)

        px = max(320, min(720, px))
        py = max(56, min(height - 52, py))

        for lx, ly in placed:
            if abs(px - lx) < 95 and abs(py - ly) < 28:
                py = py + 30 if py < height - 90 else py - 30
        placed.append((px, py))

        color = LANG_COLORS.get(repo.get("language"), DEFAULT_COLOR)
        star_r = min(5.0, 2.3 + repo["stargazers_count"] * 0.7)
        spark = star_r * 3.2
        label = repo["name"][:22]

        # 4-point cross glint path centered on (px, py)
        glint = (
            f'<path d="M {px:.1f} {py - spark:.1f} '
            f'Q {px:.1f} {py:.1f} {px + spark:.1f} {py:.1f} '
            f'Q {px:.1f} {py:.1f} {px:.1f} {py + spark:.1f} '
            f'Q {px:.1f} {py:.1f} {px - spark:.1f} {py:.1f} '
            f'Q {px:.1f} {py:.1f} {px:.1f} {py - spark:.1f} Z" '
            f'fill="#ffffff" opacity="0.72" />'
        )

        # Halo + glint + crisp white core
        repo_nodes.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{star_r * 3.2:.1f}" fill="{color}" opacity="0.22" filter="url(#glow)" />'
            f'{glint}'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{star_r:.1f}" fill="#ffffff" />'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{star_r * 0.55:.1f}" fill="{color}" />'
        )

        # Place label cleanly on the outward side with a matching color dot
        if px >= gx + 10:
            text_x, anchor = px + star_r + 8, "start"
            dot_x = px + star_r + 12 + len(label) * 6.0
        else:
            text_x, anchor = px - star_r - 8, "end"
            dot_x = px - star_r - 12 - len(label) * 6.0

        repo_nodes.append(
            f'<text x="{text_x:.1f}" y="{py + 3.8:.1f}" text-anchor="{anchor}" '
            f'fill="#e2e8f0" font-size="11" font-weight="600" '
            f'font-family="ui-sans-serif, system-ui, -apple-system, sans-serif">{esc(label)}</text>'
            f'<circle cx="{dot_x:.1f}" cy="{py + 0.5:.1f}" r="2.6" fill="{color}" />'
        )

    # Left panel language legend ("ARMS")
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
  <defs>
    <filter id="glow" x="-100%" y="-100%" width="300%" height="300%">
      <feGaussianBlur stdDeviation="4" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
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
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.55" />
      <stop offset="28%" stop-color="#cbd5e1" stop-opacity="0.22" />
      <stop offset="65%" stop-color="#8b5cf6" stop-opacity="0.08" />
      <stop offset="100%" stop-color="#050814" stop-opacity="0" />
    </radialGradient>
  </defs>

  <!-- Background & subtle slate border -->
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="url(#spaceBg)" stroke="#232d45" stroke-width="1.2" />
  <rect x="2" y="2" width="{width - 4}" height="{height - 4}" rx="13" fill="url(#outerHaze)" />

  <!-- Nebula wisps behind stars -->
  {"".join(nebula_wisps)}

  <!-- Compact luminous core -->
  <ellipse cx="{gx}" cy="{gy}" rx="68" ry="34" transform="rotate(-19 {gx} {gy})" fill="url(#coreGlow)" filter="url(#coreBlur)" />

  <!-- Stars -->
  {"".join(bg_stars)}
  {"".join(arm_stars)}

  <!-- Labeled repo stars -->
  {"".join(repo_nodes)}

  <!-- Left panel typography -->
  <text x="36" y="54" fill="#64748b" font-size="9.5" letter-spacing="1.8" font-family="monospace">REPO GALAXY</text>
  <text x="36" y="88" fill="#ffffff" font-size="26" font-weight="700" font-family="ui-sans-serif, system-ui, -apple-system, sans-serif">@{esc(data["username"])}</text>
  <text x="36" y="112" fill="#94a3b8" font-size="11.5" font-family="ui-sans-serif, system-ui, sans-serif">{data["total_stars"]} stars · {data["repo_count"]} repositories</text>
  <text x="36" y="132" fill="#64748b" font-size="10.5" font-family="ui-sans-serif, system-ui, sans-serif">Each star is a repository, sized by its stars.</text>

  <text x="36" y="226" fill="#64748b" font-size="9.5" letter-spacing="1.6" font-family="monospace">ARMS</text>
  {"".join(lang_rows)}

  <!-- Subtle footer tag -->
  <text x="{width - 22}" y="{height - 16}" text-anchor="end" fill="#475569" font-size="9.5" font-family="monospace">github.com/{esc(data["username"])}</text>
</svg>"""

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


def build_projects_svg(data: dict) -> str:
    top_repos = sorted(
        data["repos"],
        key=lambda r: (r["stargazers_count"], r["updated_at"]),
        reverse=True,
    )[:2]

    cards_svg = []
    for idx, repo in enumerate(top_repos):
        x = 2 if idx == 0 else 418
        w = 400
        lang = repo.get("language") or "Mixed"
        color = LANG_COLORS.get(lang, DEFAULT_COLOR)
        donut = build_donut_svg(repo.get("language_bytes", {}), cx=x + 350, cy=78)

        cards_svg.append(
            f"""
  <rect x="{x}" y="2" width="{w}" height="152" rx="14" fill="url(#bg)" stroke="url(#border)" stroke-width="1.5" />
  <text x="{x + 24}" y="40" fill="#ffffff" font-size="18" font-weight="bold" font-family="sans-serif">{esc(repo["name"])}</text>
  <text x="{x + 24}" y="66" fill="#94a3b8" font-size="11.5" font-family="sans-serif">{esc(truncate(repo.get("description"), 44))}</text>
  <rect x="{x + 24}" y="98" width="110" height="24" rx="12" fill="#1e293b" />
  <circle cx="{x + 38}" cy="110" r="4" fill="{color}" />
  <text x="{x + 48}" y="114" fill="#e2e8f0" font-size="11" font-family="monospace">{esc(lang)}</text>
  <text x="{x + 150}" y="114" fill="#94a3b8" font-size="11" font-family="monospace">★ {repo["stargazers_count"]}</text>
  {donut}"""
        )

    return f"""<svg width="820" height="156" viewBox="0 0 820 156" xmlns="http://www.w3.org/2000/svg">
  {shared_defs()}
  {"".join(cards_svg)}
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
  <rect x="2" y="2" width="816" height="{height - 4}" rx="14" fill="url(#bg)" stroke="url(#border)" stroke-width="1.5" />
  <text x="32" y="30" fill="#38bdf8" font-size="10" letter-spacing="1.5" font-family="monospace">LANGUAGE STACK</text>
  {"".join(bars_svg)}
</svg>"""


def build_transmission_svg(data: dict) -> str:
    return f"""<svg width="820" height="74" viewBox="0 0 820 74" xmlns="http://www.w3.org/2000/svg">
  {shared_defs()}
  <rect x="250" y="12" width="320" height="50" rx="25" fill="url(#bg)" stroke="url(#border)" stroke-width="1.5" />
  <circle cx="290" cy="37" r="6" fill="#38bdf8" filter="url(#glow)" />
  <text x="415" y="42" text-anchor="middle" fill="#e2e8f0" font-size="14" font-family="monospace">github.com/{esc(data["username"])}</text>
</svg>"""

if __name__ == "__main__":
    os.makedirs("assets", exist_ok=True)
    data = collect_profile_data()

    outputs = {
        "assets/galaxy.svg": build_galaxy_svg(data),
        "assets/projects.svg": build_projects_svg(data),
        "assets/stack.svg": build_stack_svg(data),
        "assets/transmission.svg": build_transmission_svg(data),
    }
    for path, content in outputs.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Wrote {path}")