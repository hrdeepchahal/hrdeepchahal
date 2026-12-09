"""Render the profile's contribution activity graph as an animated SVG.

Fetches the last year of contributions from the GitHub GraphQL API and
draws the last 60 days in the README's engineering drawing style.
Run by .github/workflows/activity-graph.yml; needs GITHUB_TOKEN and LOGIN.
"""
import json
import os
import urllib.request
from datetime import date

LOGIN = os.environ["LOGIN"]
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = os.environ.get("OUT", "assets/activity-graph.svg")
DAYS = 60

BG, LINE, TEXT, MUTED = "#0d1117", "#79a6dc", "#e6edf3", "#9198a1"
FONT = 'font-family="Helvetica, Arial, sans-serif"'

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch_days():
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    days.sort(key=lambda d: d["date"])
    return days[-DAYS:]


def render(days):
    W, H = 816, 260
    left, right, top, bottom = 64, W - 36, 64, H - 52
    counts = [d["contributionCount"] for d in days]
    total = sum(counts)
    peak = max(max(counts), 1)
    ymax = max(4, ((peak + 3) // 4) * 4)
    n = len(days)
    step = (right - left) / max(n - 1, 1)

    def px(i):
        return left + i * step

    def py(v):
        return bottom - (v / ymax) * (bottom - top)

    pts = [(px(i), py(c)) for i, c in enumerate(counts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"M{left},{bottom} " + " ".join(f"L{x:.1f},{y:.1f}" for x, y in pts) + f" L{right},{bottom} Z"
    length = sum(((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** 0.5 for i in range(n - 1)) + 10

    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t">',
        f'<title id="t">{total} contributions by {LOGIN} in the last {n} days</title>',
        "<style>"
        ".line{stroke-dasharray:%d;stroke-dashoffset:%d;animation:draw 2.4s ease-out .3s forwards}"
        ".fade{opacity:0;animation:fade .8s ease-out 1.8s forwards}"
        "@keyframes draw{to{stroke-dashoffset:0}}@keyframes fade{to{opacity:1}}"
        "@media (prefers-reduced-motion:reduce){.line,.fade{animation:none;stroke-dashoffset:0;opacity:1}}"
        "</style>" % (length, length),
        f'<rect width="{W}" height="{H}" rx="6" fill="{BG}"/>',
        f'<rect x="12" y="12" width="{W-24}" height="{H-24}" fill="none" stroke="{LINE}" stroke-width="2"/>',
        f'<rect x="18" y="18" width="{W-36}" height="{H-36}" fill="none" stroke="{LINE}" stroke-width="0.8" stroke-opacity="0.7"/>',
        f'<text x="{left}" y="44" {FONT} font-size="11" fill="{MUTED}">Fig. 2: Contributions, last {n} days</text>',
        f'<text x="{right}" y="44" {FONT} font-size="13" font-weight="700" fill="{TEXT}" text-anchor="end">{total} total</text>',
    ]
    for k in range(5):
        v = ymax * k / 4
        y = py(v)
        o.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{LINE}" stroke-opacity="{0.5 if k == 0 else 0.1}"/>')
        o.append(f'<text x="{left-10}" y="{y+4:.1f}" {FONT} font-size="10" fill="{MUTED}" text-anchor="end">{v:g}</text>')
    for i in range(0, n, 10):
        x = px(i)
        label = date.fromisoformat(days[i]["date"]).strftime("%d %b")
        o.append(f'<line x1="{x:.1f}" y1="{bottom}" x2="{x:.1f}" y2="{bottom+5}" stroke="{LINE}" stroke-opacity="0.6"/>')
        o.append(f'<text x="{x:.1f}" y="{bottom+20}" {FONT} font-size="10" fill="{MUTED}" text-anchor="middle">{label}</text>')
    o.append(f'<path class="fade" d="{area}" fill="{LINE}" fill-opacity="0.12"/>')
    o.append(f'<polyline class="line" points="{line}" fill="none" stroke="{LINE}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
    o.append('<g class="fade">')
    for (x, y), c in zip(pts, counts):
        if c:
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{TEXT}"/>')
    o.append("</g>")
    o.append("</svg>")
    return "\n".join(o) + "\n"


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        fh.write(render(fetch_days()))
    print(f"wrote {OUT}")
