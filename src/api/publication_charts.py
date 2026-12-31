"""Self-contained, text-labelled SVG figures from existing chart responses."""

from html import escape
from math import ceil

INK = "#1E1B4B"
PRIMARY = "#4F46E5"
ACCENT = "#818CF8"
PALETTE = (PRIMARY, ACCENT, "#A5B4FC", "#C7D2FE", "#3730A3", "#CBD5E1")
MUTED = "#64748B"
GRID = "#DFE2ED"


def _e(value):
    return escape(str(value), quote=True)


def _num(value):
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if result != result or result in (float("inf"), float("-inf")):
        return None
    return result


def _fmt(value):
    value = _num(value)
    if value is None:
        return "—"
    return f"{value:,.2f}".rstrip("0").rstrip(".") if value % 1 else f"{int(value):,}"


def _count_scale(value):
    return max(4, ceil(max(0, value) / 4) * 4)


def _svg(inner, title, width, height):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{_e(title)}"><title>{_e(title)}</title>{inner}</svg>'


def _text(x, y, text, *, size=11, color=INK, anchor="start", weight=400):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{_e(text)}</text>'


def _bars(chart, horizontal=False, histogram=False, timeline=False):
    points = chart["points"][:12]
    max_value = max(1, *(_num(p.get("value")) or 0 for p in points))
    title = chart["title"]
    unit = chart.get("unit") or ""
    if horizontal or timeline:
        height = max(145, 46 + 31 * len(points))
        left = 180
        width = 680
        parts = [_text(8, 17, unit, size=10, color=MUTED)]
        for i, point in enumerate(points):
            value = max(0, _num(point.get("value")) or 0)
            y = 35 + i * 31
            label = str(point["label"])
            if len(label) > 27:
                label = label[:24] + "…"
            parts += [_text(8, y + 12, label, size=11),
                      f'<rect x="{left}" y="{y}" width="{round(420 * value / max_value, 2)}" height="16" rx="2" fill="{PALETTE[i % len(PALETTE)]}"/>',
                      _text(615, y + 12, _fmt(value), size=11, weight=700)]
        return _svg("".join(parts), title, width, height)
    if chart.get("unit") in ("items", "PRs", "tokens", "features", "commits", "interactions", "violations"):
        max_value = _count_scale(max_value)
    width, height = 680, 265
    left, right, top, bottom = 55, 645, 28, 206
    span = right - left
    step = span / max(1, len(points))
    parts = [_text(10, 16, unit, size=10, color=MUTED)]
    for j in range(5):
        y = bottom - j * (bottom - top) / 4
        parts += [f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{GRID}"/>', _text(left - 8, y + 4, _fmt(max_value * j / 4), size=10, color=MUTED, anchor="end")]
    for i, point in enumerate(points):
        value = max(0, _num(point.get("value")) or 0)
        bar_width = min(54, step * (.84 if histogram else .65))
        x = left + step * i + (step - bar_width) / 2
        h = (bottom - top) * value / max_value
        parts += [f'<rect x="{x:.1f}" y="{bottom-h:.1f}" width="{bar_width:.1f}" height="{h:.1f}" rx="2" fill="{PALETTE[i % len(PALETTE)]}"/>',
                  _text(x + bar_width / 2, bottom - h - 5, _fmt(value), size=10, anchor="middle", weight=700),
                  _text(left + step * (i + .5), 226, str(point["label"])[:14], size=9, color=MUTED, anchor="middle")]
    return _svg("".join(parts), title, width, height)


def _grouped(chart):
    points = chart["points"][:8]
    maximum = _count_scale(max(1, *(_num(p.get(k)) or 0 for p in points for k in ("value", "secondary"))))
    left, right, bottom, top = 55, 645, 210, 35
    step = (right - left) / max(1, len(points))
    parts = [_text(12, 17, chart.get("unit") or "", size=10, color=MUTED)]
    for j in range(5):
        y = bottom - j * (bottom - top) / 4
        parts += [f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{GRID}"/>', _text(46, y + 4, _fmt(maximum * j / 4), size=10, color=MUTED, anchor="end")]
    for i, p in enumerate(points):
        center = left + step * (i + .5)
        for x, key, color in ((center - 39, "value", PRIMARY), (center + 5, "secondary", ACCENT)):
            value = max(0, _num(p.get(key)) or 0)
            h = (bottom - top) * value / maximum
            parts += [f'<rect x="{x:.1f}" y="{bottom-h:.1f}" width="34" height="{h:.1f}" rx="2" fill="{color}"/>', _text(x + 17, bottom - h - 5, _fmt(value), size=10, anchor="middle", weight=700)]
        parts.append(_text(center, 227, str(p["label"])[:20], size=10, color=MUTED, anchor="middle"))
    a, b = (chart.get("series") or ["First", "Second"])[:2]
    parts += [f'<rect x="440" y="8" width="10" height="10" fill="{PRIMARY}"/>', _text(454, 17, a, size=10), f'<rect x="535" y="8" width="10" height="10" fill="{ACCENT}"/>', _text(549, 17, b, size=10)]
    return _svg("".join(parts), chart["title"], 680, 250)


def _line(chart):
    points = chart["points"][:15]
    maximum = max(1, *(_num(p.get("value")) or 0 for p in points))
    left, right, top, bottom = 55, 645, 30, 205
    coords = []
    parts = [_text(10, 16, chart.get("unit") or "", size=10, color=MUTED)]
    for j in range(5):
        y = bottom - j * (bottom - top) / 4
        parts += [f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{GRID}"/>', _text(47, y + 4, _fmt(maximum * j / 4), size=10, color=MUTED, anchor="end")]
    for i, point in enumerate(points):
        x = left + i * (right - left) / max(1, len(points) - 1)
        y = bottom - (bottom - top) * max(0, _num(point.get("value")) or 0) / maximum
        coords.append((x, y))
    parts.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in coords)}" fill="none" stroke="{PRIMARY}" stroke-width="3"/>')
    for i, (x, y) in enumerate(coords):
        parts += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{PRIMARY}"/>', _text(x, y - 9, _fmt(points[i]["value"]), size=10, anchor="middle")]
        if i in (0, len(coords) - 1) or len(coords) <= 7:
            parts.append(_text(x, 226, str(points[i]["label"])[:12], size=9, color=MUTED, anchor="middle"))
    return _svg("".join(parts), chart["title"], 680, 250)


def _donut(chart):
    points = [p for p in chart["points"] if (_num(p.get("value")) or 0) > 0][:7]
    total = sum(_num(p["value"]) or 0 for p in points)
    if not total:
        return None
    circumference = 2 * 3.14159265 * 72
    offset = 0
    parts = [f'<circle cx="155" cy="135" r="72" fill="none" stroke="{GRID}" stroke-width="31"/>']
    for i, point in enumerate(points):
        length = circumference * (_num(point["value"]) or 0) / total
        parts.append(f'<circle cx="155" cy="135" r="72" fill="none" stroke="{PALETTE[i % len(PALETTE)]}" stroke-width="31" stroke-dasharray="{length:.2f} {circumference-length:.2f}" stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 155 135)"/>')
        offset += length
        y = 55 + i * 26
        parts += [f'<rect x="315" y="{y-10}" width="11" height="11" fill="{PALETTE[i % len(PALETTE)]}"/>', _text(334, y, str(point["label"])[:28], size=11), _text(610, y, f'{_fmt(point["value"])} ({(_num(point["value"]) or 0)/total:.0%})', size=11, anchor="end")]
    parts += [_text(155, 131, _fmt(total), size=24, anchor="middle", weight=700), _text(155, 150, chart.get("unit") or "total", size=11, color=MUTED, anchor="middle")]
    return _svg("".join(parts), chart["title"], 680, 270)


def _scatter(chart):
    points = chart["points"][:50]
    max_x = max(1, *(_num(p.get("x")) or 0 for p in points))
    max_x = ceil(max_x / 1000) * 1000 if max_x > 1000 else max_x
    max_y = max(1, *(_num(p.get("value")) or 0 for p in points))
    max_y = 100 if chart.get("unit") == "%" and max_y <= 100 else max_y
    left, right, top, bottom = 58, 640, 25, 205
    parts = [_text(8, 17, chart.get("unit") or "", size=10, color=MUTED)]
    for j in range(5):
        y = bottom - j * (bottom - top) / 4
        parts += [f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{GRID}"/>', _text(49, y + 4, _fmt(max_y * j / 4), size=10, color=MUTED, anchor="end")]
    for i, p in enumerate(points):
        x = left + (right - left) * max(0, _num(p.get("x")) or 0) / max_x
        y = bottom - (bottom - top) * max(0, _num(p.get("value")) or 0) / max_y
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{PRIMARY}" opacity=".82"><title>{_e(p["label"])}: {_fmt(p["value"])}</title></circle>')
    parts += [_text((left + right)/2, 242, "Changed lines", size=10, color=MUTED, anchor="middle"), _text(left, 220, "0", size=10, color=MUTED), _text(right, 220, _fmt(max_x), size=10, color=MUTED, anchor="end")]
    return _svg("".join(parts), chart["title"], 680, 255)


def _stacked(chart):
    points = chart["points"][:6]
    parts = []
    for i, p in enumerate(points):
        first = max(0, _num(p.get("value")) or 0)
        second = max(0, _num(p.get("secondary")) or 0)
        total = first + second
        y = 50 + i * 63
        parts += [_text(25, y - 9, p["label"], size=11, weight=700), f'<rect x="25" y="{y}" width="570" height="23" rx="3" fill="{GRID}"/>']
        if total:
            a = 570 * first / total
            parts += [f'<rect x="25" y="{y}" width="{a:.1f}" height="23" rx="3" fill="{PRIMARY}"/>', f'<rect x="{25+a:.1f}" y="{y}" width="{570-a:.1f}" height="23" rx="3" fill="{ACCENT}"/>']
        parts.append(_text(25, y + 42, f'{(chart.get("series") or ["First", "Second"])[0]}: {_fmt(first)}  ·  {(chart.get("series") or ["First", "Second"])[1]}: {_fmt(second)} {chart.get("unit") or ""}', size=10, color=MUTED))
    return _svg("".join(parts), chart["title"], 680, max(150, 65 * len(points) + 50))


def render_chart(chart):
    """Only chart presentation fields are accepted; source references are never rendered."""
    title = str(chart.get("title") or "Chart")
    points = [{"label": str(p.get("label") or ""), "value": _num(p.get("value")),
               "secondary": _num(p.get("secondary")), "x": _num(p.get("x"))}
              for p in chart.get("points", []) if isinstance(p, dict) and _num(p.get("value")) is not None]
    if not points:
        return None
    safe = {"title": title, "unit": str(chart.get("unit") or ""), "series": [str(x) for x in chart.get("series", [])[:2]], "points": points}
    kind = chart.get("type")
    if kind in ("bar", "histogram"):
        svg = _bars(safe, histogram=kind == "histogram")
    elif kind in ("horizontal", "timeline"):
        svg = _bars(safe, horizontal=True, timeline=kind == "timeline")
    elif kind == "grouped":
        svg = _grouped(safe)
    elif kind == "line":
        svg = _line(safe)
    elif kind == "donut":
        svg = _donut(safe)
    elif kind == "scatter":
        svg = _scatter(safe)
    elif kind == "stacked":
        svg = _stacked(safe)
    else:
        return None
    return {"title": title, "svg": svg, "insight": str(chart.get("insight") or ""), "unit": safe["unit"]} if svg else None
