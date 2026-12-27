#!/usr/bin/env python3
"""Draw the static fallback images of a 1.2 package from its own figures.

    python3 scripts/render_fallbacks.py courses/interactive-showcase

Writes every `fallback.image` that is an SVG path, showing plot, diagram, space, and circuit
views in their initial state. This is an authoring tool of the repository, not part of the format.
"""

from __future__ import annotations

import math
import sys
from html import escape
from pathlib import Path
from typing import Any

import check_conformance as base
import mcf12

WIDTH, PAD = 480, 44
COLORS = ["#1f5fa8", "#b8420f", "#2f7d32", "#7b3fa0", "#8a6d00", "#a3195b"]
DASH = {"dashed": "8 5", "dotted": "2 5"}
SAMPLES = 400


class Drawable(mcf12.Resources):
    """The package before its images exist."""

    def resolve(self, target: str) -> tuple[Path | None, list[mcf12.Fault]]:
        if target.endswith(".svg"):
            return self.root, []
        return super().resolve(target)


def label(text: str, x: float, y: float, anchor: str = "middle", size: int = 13, more: str = "") -> str:
    parts = []
    shift = 0
    for run in mcf12.parse_label(text):
        want = {"base": 0, "sub": 4, "sup": -5}[run["script"]]
        small = f' font-size="{size - 3}"' if want else ""
        parts.append(f'<tspan dy="{want - shift}"{small}>{escape(run["text"])}</tspan>')
        shift = want
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" '
        f'paint-order="stroke" stroke="#fff" stroke-width="3"{more}>{"".join(parts)}</text>'
    )


def rounded(value: float) -> str:
    return mcf12.js_number(float(f"{value:.3g}")).replace("-", "−")


def ticks(low: float, high: float, log: bool) -> list[float]:
    if log:
        return [10.0**k for k in range(math.ceil(math.log10(low)), math.floor(math.log10(high)) + 1)]
    raw = (high - low) / 6
    size = 10 ** math.floor(math.log10(raw))
    step = next(f * size for f in (1, 2, 5, 10) if f * size >= raw)
    return [k * step for k in range(math.ceil(low / step - 1e-9), math.floor(high / step + 1e-9) + 1)]


class Plane:
    """One plot or diagram, drawn with its top at `top`."""

    def __init__(self, figure: mcf12.Figure, index: int, env: dict[str, Any], top: float) -> None:
        self.figure, self.index, self.env, self.top = figure, index, env, top
        self.view = figure.data["views"][index]
        self.plot = self.view["type"] == "plot"
        if self.plot:
            self.x = (self.view["x"]["minimum"], self.view["x"]["maximum"])
            self.y = (self.view["y"]["minimum"], self.view["y"]["maximum"])
        else:
            self.x, self.y = (tuple(self.view["extent"][a]) for a in ("x", "y"))
        self.logs = [self.plot and self.view[a].get("scale") == "log" for a in ("x", "y")]
        self.left = PAD + 8 if self.plot else 8
        self.inner = WIDTH - self.left - (14 if self.plot else 8)
        equal = not self.plot or self.view.get("aspect") == "equal"
        ratio = (self.y[1] - self.y[0]) / (self.x[1] - self.x[0]) if equal else 0.6
        self.height = min(self.inner * ratio, 460)
        self.shapes: list[str] = []
        self.labels: list[str] = []
        self.boxes: list[tuple[float, float, float, float]] = []

    def at(self, x: float, y: float) -> tuple[float, float]:
        out = []
        for value, (low, high), log in zip((x, y), (self.x, self.y), self.logs):
            if log:
                value, low, high = (math.log10(max(v, 1e-300)) for v in (value, low, high))
            out.append((value - low) / (high - low))
        limit = lambda v: max(-20.0, min(21.0, v))  # noqa: E731
        return self.left + limit(out[0]) * self.inner, self.top + (1 - limit(out[1])) * self.height

    def path(self, points: list[Any], style: str, closed: bool = False) -> None:
        commands, pen = [], False
        for point in points:
            if point is None or None in point:
                pen = False
                continue
            x, y = self.at(*point)
            commands.append(f"{'L' if pen else 'M'}{x:.1f} {y:.1f}")
            pen = True
        if commands:
            self.shapes.append(f'<path d="{"".join(commands)}{"Z" if closed else ""}" {style}/>')

    def note(self, text: str, x: float | None, y: float | None, dx: float = 8, dy: float = -8) -> None:
        if x is None or y is None or not (self.x[0] <= x <= self.x[1] and self.y[0] <= y <= self.y[1]):
            return
        px, py = self.at(x, y)
        wide = 7 * sum(len(run["text"]) for run in mcf12.parse_label(text))
        # Take the first place that hides no earlier label.
        for shift in (dy, 18, dy - 16, 34, dy - 32, 50):
            for side in ("end", "start") if px + wide > WIDTH - 20 else ("start", "end"):
                left = px - dx - wide if side == "end" else px + dx
                line = min(max(py + shift, self.top + 12), self.top + self.height - 4)
                box = (left, line - 12, left + wide, line + 4)
                if not any(box[0] < q[2] and q[0] < box[2] and box[1] < q[3] and q[1] < box[3] for q in self.boxes):
                    self.boxes.append(box)
                    self.labels.append(label(text, px + (-dx if side == "end" else dx), line, side))
                    return

    def draw(self) -> list[str]:
        for number, mark in enumerate(self.view["marks"]):
            self.mark(number, mark)
        clip = f"clip{self.index}"
        box = f'x="{self.left}" y="{self.top:.1f}" width="{self.inner}" height="{self.height:.1f}"'
        out = [f'<clipPath id="{clip}"><rect {box}/></clipPath>']
        if self.plot:
            out += self.axes()
        out += [f'<g clip-path="url(#{clip})">', *self.shapes, "</g>", *self.labels]
        return out

    def axes(self) -> list[str]:
        out = []
        bottom = self.top + self.height
        for k, axis in enumerate(("x", "y")):
            spec, bounds = self.view[axis], (self.x, self.y)[k]
            for value in ticks(*bounds, self.logs[k]):
                x, y = self.at(value, self.y[0]) if k == 0 else self.at(self.x[0], value)
                end = (x, self.top) if k == 0 else (self.left + self.inner, y)
                out.append(f'<path d="M{x:.1f} {y:.1f}L{end[0]:.1f} {end[1]:.1f}" stroke="#ddd"/>')
                place = (x, bottom + 16, "middle") if k == 0 else (self.left - 6, y + 4, "end")
                out.append(label(rounded(value), *place, size=11))
            name = spec.get("label", "") + (f" ({spec['unit']})" if "unit" in spec else "")
            if k == 0:
                out.append(label(name, self.left + self.inner / 2, bottom + 33))
            else:
                x, y = 13, self.top + self.height / 2
                out.append(label(name, x, y, more=f' transform="rotate(-90 {x} {y:.1f})"'))
        frame = f"M{self.left} {self.top:.1f}V{bottom:.1f}H{self.left + self.inner}"
        return [*out, f'<path d="{frame}" fill="none" stroke="#222" stroke-width="1.5"/>']

    def mark(self, number: int, mark: dict[str, Any]) -> None:
        kind = mark["type"]
        color = "#8b949e" if mark.get("emphasis") == "muted" else COLORS[mark.get("series", 1) - 1]
        width = {"strong": 3.5, "muted": 1.2}.get(mark.get("emphasis", ""), 2.2)
        dash = f' stroke-dasharray="{DASH[mark["line"]]}"' if mark.get("line", "solid") in DASH else ""
        filled = f'fill="{color}" fill-opacity="0.22"' if mark.get("fill") or kind == "area" else 'fill="none"'
        style = f'{filled} stroke="{color}" stroke-width="{width}"{dash} stroke-linejoin="round"'
        for index in self.figure.copies(mark.get("repeat"), self.env):
            value = lambda source, *extra: self.figure.value(source, self.env, *index, *extra)  # noqa: E731
            if not value(mark.get("when", True)):
                continue
            pair = lambda p: [value(v) for v in p]  # noqa: E731
            text = mark.get("label", "")
            if "value" in mark:
                amount = value(mark["value"])
                shown = rounded(amount) if amount is not None else "undefined"
                text += f" = {shown}" + (f" {mark['unit']}" if "unit" in mark else "")
            anchor: list[Any] = [None, None]
            if kind in {"function", "area", "parametric"}:
                variable = mark.get("variable", "x")
                low, high = pair(mark.get("domain", self.x))
                grid = [low + (high - low) * i / SAMPLES for i in range(SAMPLES + 1)]
                if kind == "parametric":
                    points = [[value(mark[a], (variable, s)) for a in ("x", "y")] for s in grid]
                else:
                    points = [[s, value(mark["expression"], (variable, s))] for s in grid]
                if kind == "area":
                    points += [[s, value(mark.get("to", 0), (variable, s))] for s in reversed(grid)]
                self.path(points, style, closed=kind == "area")
                inside = [p for p in points if None not in p and self.y[0] < p[1] < self.y[1] and self.x[0] < p[0] < self.x[1]]
                anchor = inside[int(len(inside) * 0.8)] if inside else anchor
            elif kind in {"segment", "arrow"}:
                a, b = pair(mark["from"]), pair(mark["to"])
                if None in a + b:
                    continue
                self.path([a, b], style)
                if kind == "arrow":
                    self.head(a, b, color)
                anchor = b if kind == "arrow" else [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
            elif kind == "line":
                if "through" in mark:
                    (px, py), slope = pair(mark["through"]), value(mark["slope"])
                    if slope is None:
                        continue
                    ends = [[x, py + slope * (x - px)] for x in self.x]
                    middle = self.x[0] + 0.9 * (self.x[1] - self.x[0])
                    anchor = [middle, py + slope * (middle - px)]
                elif "x" in mark:
                    x = value(mark["x"])
                    ends = [[x, self.y[0]], [x, self.y[1]]]
                    anchor = [x, self.y[0] + 0.94 * (self.y[1] - self.y[0])]
                else:
                    y = value(mark["y"])
                    ends = [[self.x[0], y], [self.x[1], y]]
                    anchor = [self.x[0] + 0.72 * (self.x[1] - self.x[0]), y]
                self.path(ends, style)
            elif kind in {"polyline", "polygon", "rectangle"}:
                points = [pair(p) for p in mark["points"]] if "points" in mark else []
                if kind == "rectangle":
                    (a, b), (c, d) = pair(mark["from"]), pair(mark["to"])
                    points = [[a, b], [c, b], [c, d], [a, d]]
                self.path(points, style, closed=kind != "polyline")
                if not any(None in p for p in points):
                    anchor = [sum(p[k] for p in points) / len(points) for k in (0, 1)]
            elif kind in {"circle", "ellipse", "arc"}:
                cx, cy = pair(mark["center"])
                rx = value(mark.get("radius", mark.get("rx")))
                ry = value(mark.get("radius", mark.get("ry")))
                turn = value(mark.get("rotation", 0))
                low, high = (value(mark["start"]), value(mark["end"])) if kind == "arc" else (0, 2 * math.pi)
                grid = [low + (high - low) * i / 72 for i in range(73)]
                points = [
                    [cx + rx * math.cos(s) * math.cos(turn) - ry * math.sin(s) * math.sin(turn),
                     cy + rx * math.cos(s) * math.sin(turn) + ry * math.sin(s) * math.cos(turn)]
                    for s in grid
                ]
                self.path(points, style)
                anchor = [cx, cy + ry]
            elif kind == "angle":
                vertex, a, b = (pair(mark[k]) for k in ("vertex", "from", "to"))
                if None in vertex + a + b:
                    continue
                first = math.atan2(a[1] - vertex[1], a[0] - vertex[0])
                sweep = (math.atan2(b[1] - vertex[1], b[0] - vertex[0]) - first) % (2 * math.pi)
                size = 0.06 * (self.x[1] - self.x[0])
                self.path(
                    [[vertex[0] + size * math.cos(first + sweep * i / 20), vertex[1] + size * math.sin(first + sweep * i / 20)] for i in range(21)],
                    style,
                )
            elif kind == "point":
                anchor = [value(mark["x"]), value(mark["y"])]
                if None not in anchor:
                    x, y = self.at(*anchor)
                    ring = ' stroke="#fff" stroke-width="1.5"'
                    self.shapes.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{5.5 if mark.get("drag") else 4}" fill="{color}"{ring}/>')
            elif kind == "text":
                x, y = self.at(*pair(mark["at"]))
                self.labels.append(label(mark["text"], x, y + 4, mark.get("align", "middle")))
            elif kind in {"data", "trajectory"}:
                copy = mcf12.evaluate_mark(self.figure, self.index, number)[0]
                points = [list(p) for p in zip(copy["x"], copy["y"])]
                if kind == "trajectory" or mark.get("as") == "line":
                    self.path(points, style)
                    defined = [p for p in points if None not in p]
                    anchor = defined[len(defined) // 3] if defined else anchor
                else:
                    for point in (p for p in points if None not in p):
                        x, y = self.at(*point)
                        self.shapes.append(f'<rect x="{x - 4:.1f}" y="{y - 4:.1f}" width="8" height="8" fill="{color}"/>')
                    anchor = points[1] if len(points) > 1 else anchor
            elif kind == "contour":
                self.contour(mark, value, style)
            elif kind == "vector_field":
                self.field(mark, value, color)
            if text:
                self.note(text, *anchor)

    def head(self, a: list[float], b: list[float], color: str, size: float = 9) -> None:
        (x0, y0), (x1, y1) = self.at(*a), self.at(*b)
        length = math.hypot(x1 - x0, y1 - y0)
        if length < 1:
            return
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        size = min(size, length)
        base_x, base_y = x1 - size * ux, y1 - size * uy
        half = size * 0.45
        self.shapes.append(
            f'<path d="M{x1:.1f} {y1:.1f}L{base_x - half * uy:.1f} {base_y + half * ux:.1f}'
            f'L{base_x + half * uy:.1f} {base_y - half * ux:.1f}Z" fill="{color}"/>'
        )

    def field(self, mark: dict[str, Any], value: Any, color: str) -> None:
        columns, rows = mark.get("columns", 15), mark.get("rows", 11)
        dx, dy = (self.x[1] - self.x[0]) / columns, (self.y[1] - self.y[0]) / rows
        arrows = []
        for i in range(columns):
            for j in range(rows):
                x, y = self.x[0] + (i + 0.5) * dx, self.y[0] + (j + 0.5) * dy
                u, v = (value(mark[a], ("x", x), ("y", y)) for a in ("x", "y"))
                if u is not None and v is not None and math.hypot(u, v) > 0:
                    arrows.append((x, y, u, v, math.hypot(u, v)))
        largest = max((a[4] for a in arrows), default=1)
        for x, y, u, v, size in arrows:
            scale = 0.8 * min(dx, dy) / (size if mark.get("length") == "uniform" else largest)
            a, b = [x - u * scale / 2, y - v * scale / 2], [x + u * scale / 2, y + v * scale / 2]
            self.path([a, b], f'stroke="{color}" stroke-width="1.3" fill="none"')
            self.head(a, b, color, 6)

    def contour(self, mark: dict[str, Any], value: Any, style: str, columns: int = 72, rows: int = 48) -> None:
        xs = [self.x[0] + (self.x[1] - self.x[0]) * i / columns for i in range(columns + 1)]
        ys = [self.y[0] + (self.y[1] - self.y[0]) * j / rows for j in range(rows + 1)]
        grid = [[value(mark["expression"], ("x", x), ("y", y)) for x in xs] for y in ys]
        for level in mark["levels"]:
            pieces = []
            for j in range(rows):
                for i in range(columns):
                    corners = [(xs[i], ys[j], grid[j][i]), (xs[i + 1], ys[j], grid[j][i + 1]),
                               (xs[i + 1], ys[j + 1], grid[j + 1][i + 1]), (xs[i], ys[j + 1], grid[j + 1][i])]
                    if any(c[2] is None for c in corners):
                        continue
                    cuts = []
                    for (x0, y0, a), (x1, y1, b) in zip(corners, corners[1:] + corners[:1]):
                        if (a < level) != (b < level):
                            s = (level - a) / (b - a)
                            cuts.append(self.at(x0 + s * (x1 - x0), y0 + s * (y1 - y0)))
                    for (px, py), (qx, qy) in zip(cuts[::2], cuts[1::2]):
                        pieces.append(f"M{px:.1f} {py:.1f}L{qx:.1f} {qy:.1f}")
            if pieces:
                self.shapes.append(f'<path d="{"".join(pieces)}" {style}/>')


def draw_space(figure: mcf12.Figure, view: dict[str, Any], env: dict[str, Any], top: float) -> tuple[list[str], float]:
    camera = view.get("camera", {})
    a, h = math.radians(camera.get("azimuth", -60)), math.radians(camera.get("elevation", 30))
    axes = [(view[k]["minimum"], view[k]["maximum"]) for k in "xyz"]
    size = 340

    def project(p: list[float]) -> tuple[float, float, float]:
        x, y, z = ((v - low) / (high - low) * 2 - 1 for v, (low, high) in zip(p, axes))
        right = -x * math.sin(a) + y * math.cos(a)
        up = -x * math.sin(h) * math.cos(a) - y * math.sin(h) * math.sin(a) + z * math.cos(h)
        depth = x * math.cos(h) * math.cos(a) + y * math.cos(h) * math.sin(a) + z * math.sin(h)
        return WIDTH / 2 + right * size * 0.36, top + size / 2 - up * size * 0.36, depth

    items: list[tuple[float, str]] = []
    low = [r[0] for r in axes]
    for k, name in enumerate("xyz"):
        end = list(low)
        end[k] = axes[k][1]
        p, q = project(low), project(end)
        items.append((-9, f'<path d="M{p[0]:.1f} {p[1]:.1f}L{q[0]:.1f} {q[1]:.1f}" stroke="#555"/>'))
        items.append((9, label(view[name].get("label", name), q[0], q[1] - 4)))
    for mark in view["marks"]:
        color = COLORS[mark.get("series", 1) - 1]
        if mark["type"] == "surface":
            n = 20
            xs, ys = ([r[0] + (r[1] - r[0]) * i / n for i in range(n + 1)] for r in axes[:2])
            z = [[figure.value(mark["expression"], env, ("x", x), ("y", y)) for x in xs] for y in ys]
            for j in range(n):
                for i in range(n):
                    corners = [[xs[i], ys[j], z[j][i]], [xs[i + 1], ys[j], z[j][i + 1]], [xs[i + 1], ys[j + 1], z[j + 1][i + 1]], [xs[i], ys[j + 1], z[j + 1][i]]]
                    points = [project(c) for c in corners]
                    d = "L".join(f"{x:.1f} {y:.1f}" for x, y, _ in points)
                    light = 0.25 + 0.55 * (sum(c[2] for c in corners) / 4 - axes[2][0]) / (axes[2][1] - axes[2][0])
                    items.append((sum(p[2] for p in points) / 4, f'<path d="M{d}Z" fill="{color}" fill-opacity="{light:.2f}" stroke="{color}" stroke-width="0.5"/>'))
        elif mark["type"] == "curve":
            first, last = (figure.value(v, env) for v in mark["domain"])
            points = [project([figure.value(mark[k], env, (mark["variable"], first + (last - first) * i / 60)) for k in "xyz"]) for i in range(61)]
            d = "L".join(f"{x:.1f} {y:.1f}" for x, y, _ in points)
            items.append((8, f'<path d="M{d}" fill="none" stroke="{color}" stroke-width="3"/>'))
            items.append((9, label(mark.get("label", ""), points[-1][0], points[-1][1] - 6)))
        elif mark["type"] == "point":
            x, y, _ = project([figure.value(mark[k], env) for k in "xyz"])
            items.append((8, f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}" stroke="#fff"/>'))
            items.append((9, label(mark.get("label", ""), x + 12, y - 6)))
        else:
            raise SystemExit(f"This tool does not draw a {mark['type']} in space.")
    return [text for _, text in sorted(items, key=lambda item: item[0])], size


def draw_circuit(figure: mcf12.Figure, view: dict[str, Any], env: dict[str, Any], top: float) -> tuple[list[str], float]:
    ends = [c[k] for c in view["components"] for k in ("from", "to", "at") if k in c]
    unit = min(48.0, (WIDTH - 160) / max(max(p[0] for p in ends), 1))
    left = (WIDTH - unit * max(p[0] for p in ends)) / 2
    at = lambda p: (left + p[0] * unit, top + 36 + p[1] * unit)  # noqa: E731
    line = 'fill="none" stroke="#222" stroke-width="2.2"'
    out = []
    for c in view["components"]:
        kind = c["type"]
        if kind in {"ground", "node"}:
            x, y = at(c["at"])
            out.append(f'<circle cx="{x}" cy="{y}" r="4" fill="#222"/>' if kind == "node" else
                       f'<path d="M{x} {y}v14M{x - 12} {y + 14}h24M{x - 7} {y + 19}h14M{x - 3} {y + 24}h6" {line}/>')
            continue
        (x0, y0), (x1, y1) = at(c["from"]), at(c["to"])
        mx_, my = (x0 + x1) / 2, (y0 + y1) / 2
        length, angle = math.hypot(x1 - x0, y1 - y0), math.degrees(math.atan2(y1 - y0, x1 - x0))
        half = length / 2
        body = {
            "wire": f"M{-half} 0H{half}",
            "resistor": f"M{-half} 0H-22M22 0H{half}M-22 -9H22V9H-22Z",
            "capacitor": f"M{-half} 0H-5M5 0H{half}M-5 -15V15M5 -15V15",
            "battery": f"M{-half} 0H-5M5 0H{half}M-5 -8V8M5 -17V17",
            "switch": f"M{-half} 0H-20M20 0H{half}M-20 0L{'20 0' if figure.value(c.get('closed', True), env) else '16 -18'}",
        }.get(kind)
        if body is None:
            raise SystemExit(f"This tool does not draw a {kind}.")
        out.append(f'<path transform="translate({mx_:.1f} {my:.1f}) rotate({angle:.0f})" d="{body}" {line}/>')
        text = c.get("label", "")
        if "value" in c:
            text += f" = {rounded(figure.value(c['value'], env))}" + (f" {c['unit']}" if "unit" in c else "")
        if y0 == y1:
            out.append(label(text, mx_, my - 22))
        else:
            out.append(label(text, mx_ + (-24 if mx_ < WIDTH / 2 else 24), my + 4, "end" if mx_ < WIDTH / 2 else "start"))
    return out, 80 + unit * max(p[1] for p in ends)


def draw(figure: mcf12.Figure) -> str:
    env = figure.environment()
    body: list[str] = []
    top = 10.0
    for index, view in enumerate(figure.data["views"]):
        if view["type"] in {"plot", "diagram"}:
            plane = Plane(figure, index, env, top)
            body += plane.draw()
            top += plane.height + (50 if plane.plot else 14)
        elif view["type"] in {"space", "circuit"}:
            shapes, height = (draw_space if view["type"] == "space" else draw_circuit)(figure, view, env, top)
            body += shapes
            top += height + 10
    title = escape(" ".join(figure.data["description"].split()), quote=True)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {top:.0f}" role="img" aria-label="{title}" '
        f'font-family="system-ui, sans-serif" fill="#222">\n<rect width="{WIDTH}" height="{top:.0f}" fill="#fff"/>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def main() -> None:
    root = Path(sys.argv[1]).resolve()
    manifest, _ = base.load_yaml(root / "manifest.yaml")
    resources = Drawable(root, {a["id"]: a["source"] for a in manifest.get("assets", [])})
    for lesson in sorted(root.rglob("*.mcf")):
        for activity in mcf12.split_activities(mcf12.split_lesson(lesson.read_text(encoding="utf-8"))[1]):
            for segment in activity["segments"]:
                if segment["info"] != "mcf-figure":
                    continue
                data = mcf12.load("\n".join(segment["lines"]))
                image = data.get("fallback", {}).get("image", "")
                if not image.endswith(".svg"):
                    continue
                figure, faults = mcf12.check_figure(data, resources)
                if figure is None:
                    raise SystemExit(f"{lesson}: {data.get('id')}: {faults}")
                (root / image).parent.mkdir(parents=True, exist_ok=True)
                (root / image).write_text(draw(figure), encoding="utf-8")
                print(image)


if __name__ == "__main__":
    main()
