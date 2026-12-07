#!/usr/bin/env python3
"""Draw the profile graphs in the banner's colours. Standard library only."""
import datetime as dt
import json
import os
import re
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

USER = "VNalbalwar"
OUT = Path(__file__).resolve().parent.parent / "assets"

BG, EMPTY, ACCENT, SOFT = "#0e1020", "#1a1d36", "#4a5cff", "#8e9bff"
TEXT, MUTED = "#eef0f6", "#a9adc4"
LEVELS = [EMPTY, "#252c6b", "#3441a8", ACCENT, SOFT]
MONO = "'Geist Mono','SFMono-Regular',Menlo,Consolas,monospace"
SERIF = "'Instrument Serif','Iowan Old Style',Georgia,serif"


def fetch(url, token=None):
    headers = {"User-Agent": "profile-graphs"}
    if token:
        headers["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read().decode()


def contributions():
    page = fetch(f"https://github.com/users/{USER}/contributions")
    counts = {}
    for cell_id, body in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)</tool-tip>', page):
        number = re.match(r"\s*([\d,]+) contribution", body)
        counts[cell_id] = int(number.group(1).replace(",", "")) if number else 0
    days = []
    for tag in re.findall(r"<td[^>]*data-date=[^>]*>", page):
        attr = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        days.append((dt.date.fromisoformat(attr["data-date"]), int(attr["data-level"]), counts[attr["id"]]))
    # Fail loudly rather than overwrite good graphs with empty ones.
    if len(days) < 300:
        raise SystemExit("could not read the contribution calendar")
    return sorted(days)


def streaks(days):
    longest = run = 0
    for _, _, count in days:
        run = run + 1 if count else 0
        longest = max(longest, run)
    recent = days if days[-1][2] else days[:-1]  # today may not have a commit yet
    current = 0
    for _, _, count in reversed(recent):
        if not count:
            break
        current += 1
    return current, longest


def svg(width, height, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
            f'height="{height}" role="img" aria-label="{escape(label)}">'
            f'<rect width="{width}" height="{height}" rx="22" fill="{BG}"/>{body}</svg>\n')


def text(x, y, value, size=18, fill=MUTED, font=MONO, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" {extra}>{escape(str(value))}</text>')


def snake(days):
    step, size, left, top = 20, 16, 71, 78
    first = days[0][0]
    offset = (first.weekday() + 1) % 7  # GitHub weeks start on Sunday
    cells = {}
    for date, level, _ in days:
        week, day = divmod((date - first).days + offset, 7)
        cells[(week, day)] = level
    weeks = max(w for w, _ in cells) + 1

    # Down one column, up the next.
    route = [(w, d) for w in range(weeks) for d in (range(7) if w % 2 == 0 else range(6, -1, -1))]
    tick, length = 0.07, 6
    total = (len(route) + length) * tick + 1.5

    def centre(w, d):
        return left + w * step + size / 2, top + d * step + size / 2

    body = text(left, 48, "MY YEAR IN COMMITS", 17, SOFT, extra='letter-spacing="3"')
    body += text(left + weeks * step - 4, 48, f"{sum(c for *_, c in days)} contributions", 15, anchor="end")
    for index, (w, d) in enumerate(route):
        if (w, d) not in cells:
            continue
        colour = LEVELS[cells[(w, d)]]
        body += f'<rect x="{left + w * step}" y="{top + d * step}" width="{size}" height="{size}" rx="4" fill="{colour}">'
        if cells[(w, d)]:
            eaten = index * tick / total
            body += (f'<animate attributeName="fill" dur="{total:.2f}s" repeatCount="indefinite" calcMode="discrete" '
                     f'values="{colour};{EMPTY}" keyTimes="0;{eaten:.4f}"/>')
        body += "</rect>"

    path = "M" + " L".join(f"{x},{y}" for x, y in (centre(*p) for p in route))
    travel = (len(route) - 1) * tick
    for part in reversed(range(length)):
        side = size - part * 1.4
        begin = part * tick
        end = (travel + 0.001) / total
        body += (f'<rect x="{-side / 2}" y="{-side / 2}" width="{side}" height="{side}" rx="5" fill="{TEXT}" '
                 f'opacity="0"><set attributeName="opacity" to="{1 - part * 0.12:.2f}" begin="{begin:.2f}s"/>'
                 f'<animateMotion dur="{total:.2f}s" begin="{begin:.2f}s" repeatCount="indefinite" calcMode="linear" '
                 f'keyPoints="0;1;1" keyTimes="0;{end:.4f};1" path="{path}"/></rect>')
    return svg(1200, 250, "A snake eating my GitHub contribution graph", body)


def activity(days):
    current, longest = streaks(days)
    figures = [(sum(c for *_, c in days), "contributions this year"),
               (sum(1 for *_, c in days if c), "active days"),
               (current, "day current streak"),
               (longest, "day longest streak")]
    body = text(72, 56, "ACTIVITY", 17, SOFT, extra='letter-spacing="3"')
    for i, (value, label) in enumerate(figures):
        x = 72 + i * 270
        body += text(x, 132, value, 64, TEXT, SERIF) + text(x, 164, label, 15)

    weeks = [sum(c for *_, c in days[i:i + 7]) for i in range(len(days) % 7, len(days), 7)]
    left, right, base, rise = 72, 1128, 340, 130
    peak = max(weeks) or 1
    points = [(left + i * (right - left) / (len(weeks) - 1), base - w / peak * rise) for i, w in enumerate(weeks)]
    line = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        mid = (x0 + x1) / 2
        line += f" C{mid:.1f},{y0:.1f} {mid:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
    body += (f'<defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">'
             f'<stop offset="0" stop-color="{ACCENT}" stop-opacity=".75"/>'
             f'<stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></linearGradient></defs>')
    body += f'<path d="{line} L{right},{base} L{left},{base} Z" fill="url(#fade)"/>'
    body += f'<path d="{line}" fill="none" stroke="{SOFT}" stroke-width="2.5"/>'
    seen = None
    for i in range(len(weeks)):
        date = days[len(days) % 7 + i * 7][0]
        if date.month != seen and date.month % 2 == 0:
            body += text(f"{points[i][0]:.1f}", 372, date.strftime("%b"), 14, anchor="middle")
        seen = date.month
    body += text(right, 56, "commits per week", 15, anchor="end")
    return svg(1200, 400, "Contribution totals, streaks and weekly activity", body)


def languages():
    repos = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100", os.environ.get("GITHUB_TOKEN")))
    tally = Counter(r["language"] for r in repos if r["language"] and not r["fork"])
    total = sum(tally.values())
    rows = tally.most_common(5)
    if total - sum(n for _, n in rows):
        rows.append(("Other", total - sum(n for _, n in rows)))
    shades = [SOFT, "#6c7cff", ACCENT, "#3a49c9", "#2c379a", "#252c6b"]

    body = text(72, 56, "LANGUAGES", 17, SOFT, extra='letter-spacing="3"')
    body += text(1128, 56, "main language of each public repo", 15, anchor="end")
    body += '<clipPath id="bar"><rect x="72" y="82" width="1056" height="22" rx="11"/></clipPath><g clip-path="url(#bar)">'
    x = 72.0
    for (_, n), shade in zip(rows, shades):
        width = 1056 * n / total
        body += f'<rect x="{x:.1f}" y="82" width="{width:.1f}" height="22" fill="{shade}"/>'
        x += width
    body += "</g>"
    for i, ((name, n), shade) in enumerate(zip(rows, shades)):
        column, row = i % 3, i // 3
        x, y = 72 + column * 360, 146 + row * 36
        body += f'<circle cx="{x + 7}" cy="{y - 6}" r="7" fill="{shade}"/>'
        body += text(x + 26, y, name, 18, TEXT) + text(x + 270, y, f"{100 * n / total:.0f}%", 16, anchor="end")
    return svg(1200, 212, "Languages used across my public repositories", body)


def main():
    days = contributions()
    drawings = {"snake.svg": snake(days), "activity.svg": activity(days), "languages.svg": languages()}
    OUT.mkdir(exist_ok=True)
    for name, content in drawings.items():
        (OUT / name).write_text(content)
        print("wrote", name)


if __name__ == "__main__":
    main()
