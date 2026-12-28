"""Vector artwork shared by the README and the offline map."""

import math
from collections import defaultdict


def paths(lines, color, width, opacity=1):
    return (
        f'<path fill="none" stroke="{color}" stroke-width="{width}" opacity="{opacity}" '
        f'd="{" ".join(lines)}"/>'
    )


def terrain(river):
    # The road grid and contours are illustrative and never enter the model.
    defs = """<defs>
    <pattern id="blocks" width="90" height="114" patternUnits="userSpaceOnUse" patternTransform="rotate(-19)">
      <path d="M0 0H90V114H0Z M0 25H90 M0 66H90 M55 0V66 M24 66V114" stroke="#36555e" stroke-width="1.25" fill="none"/>
      <path d="M12 12H42 M68 46H80 M35 81H78 M42 98H78 M10 36V54" stroke="#243e46" stroke-width="6"/>
    </pattern>
    <pattern id="east" width="68" height="82" patternUnits="userSpaceOnUse" patternTransform="rotate(21)">
      <path d="M0 0H68V82H0Z M0 31H68 M25 31V82 M45 0V31 M25 61H68" stroke="#405964" stroke-width="1.2" fill="none"/>
    </pattern>
    <radialGradient id="glow"><stop stop-color="#5afdd8" stop-opacity=".26"/><stop offset="1" stop-color="#24eeb8" stop-opacity="0"/></radialGradient>
    <clipPath id="extent"><rect width="800" height="500"/></clipPath>
    </defs>"""
    layers = [
        defs,
        '<g clip-path="url(#extent)"><path fill="#102730" d="M0 0H800V500H0Z"/>',
        '<path fill="url(#blocks)" opacity=".78" d="M0 0H462L420 180 302 244 183 510H0Z"/>',
        '<path fill="url(#east)" opacity=".74" d="M462 0H800V500H183L302 244 420 180Z"/>',
    ]
    for x, y in [(16, 14), (807, 468), (781, -26), (21, 484), (263, 14)]:
        contours = []
        for r in range(17, 162 if x != 263 else 92, 9):
            points = []
            for t in range(81):
                a = t * math.pi / 40
                d = r * (1 + 0.14 * math.cos(3 * a) + 0.08 * math.sin(5 * a + r / 90))
                points.append(f"{x + d * math.cos(a):.0f},{y + d * math.sin(a) * 0.84:.0f}")
            contours.append("M" + " ".join(points))
        layers.append(paths(contours, "#559889", 0.95, 0.35))
    roads = [
        "M-8 263L255 176 308 154 420 117 675 28 811 12",
        "M118 -12L218 286 156 398 94 518",
        "M-8 118L194 51 395 123 470 158 657 222 820 235",
        "M0 447L150 408 289 432 456 317 580 365 812 453",
        "M709 -8L604 212 571 366 505 509",
        "M354 -8L408 141 381 224 325 369 275 510",
        "M-8 345L136 304 289 434 455 490 630 468 814 382",
    ]
    layers.append(paths(roads, "#4b6167", 2.5, 0.85))
    channel = "M" + " ".join(f"{x},{river(x):.1f}" for x in range(-20, 822, 10))
    for color, width in [("#345762", 40), ("#122b35", 38), ("#457177", 30), ("#071a25", 28)]:
        layers.append(paths([channel], color, width))
    for x, dx in [(84, 6), (219, -3), (381, -11), (586, -8), (722, 9)]:
        y = round(river(x))
        bridge = [f"M{x - dx} {y - 28}l{dx * 2} 56"]
        layers.append(paths(bridge, "#17282f", 7))
        layers.append(paths(bridge, "#62828a", 3))
    return "".join(layers) + "</g>"


def dots(cells, growth=False):
    groups = defaultdict(list)
    for x, y, n, g in cells:
        r = min(6, round(math.sqrt((n + (g if growth else 0)) / 6)))
        if r:
            groups[r].append(f"M{x} {y}h.01")
    palette = ["#498988", "#52b4a7", "#62dcca", "#85f8d5", "#b8ffe0", "#e6ffdc"]
    return (
        '<g stroke-linecap="round">'
        + "".join(
            paths(group, palette[r - 1], r * 1.5, min(0.3 + r * 0.13, 0.99))
            for r, group in sorted(groups.items())
        )
        + "</g>"
    )


def practices(clinics):
    return "".join(
        f'<g transform="translate({x} {y})"><circle r="10" fill="#102630" stroke="#ffc176" stroke-width="1.4"/>'
        f'<path d="M-5 0H5M0 -5V5" stroke="#ffc176" stroke-width="2.6"/><title>{staff}</title></g>'
        for x, y, staff in clinics
    )


def rings(x, y):
    return (
        f'<g transform="translate({x} {y})" fill="none" stroke="#a7ffd5">'
        '<circle r="181" fill="url(#glow)" stroke="none"/>'
        '<circle r="125" stroke-dasharray="5 5" opacity=".85" stroke-width="1.5"/>'
        '<circle r="62.5" opacity=".52"/><circle r="36" opacity=".9" stroke-width="1.7"/>'
        '<circle r="27" opacity=".3" fill="#77ffd4"/></g>'
    )


def cover(data, land):
    def frame(index):
        rows = data["cases"][index]
        best = max(range(3), key=lambda i: rows[i]["score"])
        parts = [
            dots(data["cells"], index > 0),
            rings(*data["sites"][best]),
            practices(data["clinics"]),
        ]
        for i, ((x, y), row) in enumerate(zip(data["sites"], rows)):
            fill, fg = ("#83ffce", "#0c2528") if i == best else ("#112631", "#f3fbff")
            parts.append(f"""<g transform="translate({x} {y})" fill="{fill}">
              <circle r="17" stroke="#e3fff5" stroke-width="2"/>
              <rect x="25" y="-19" width="94" height="38" rx="7" stroke="{fg}" stroke-opacity=".5"/>
              <g fill="{fg}" text-anchor="middle" font-weight="700">
              <text y="7" font-size="21">{"ABC"[i]}</text><text x="72" y="8" font-size="24">{row["score"]:,.0f}</text></g>
              </g>""")
        label = "01   /   BASELINE" if not index else "02   /   +6,000 RESIDENTS AT C"
        parts.append(
            f'<rect x="353" y="448" width="416" height="38" rx="6" fill="#081a22" opacity=".96"/>'
            f'<text x="748" y="473" fill="#c7ede6" class="label" font-size="16" text-anchor="end">DEMO   ·   {label}</text>'
        )
        return "".join(parts)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1360 500" width="1360" height="500" role="img" aria-labelledby="title desc">
<title id="title">Dental Location Explorer</title>
<desc id="desc">In a synthetic city, the highest single-dentist score shifts from site B to site C when 6,000 residents move near C. The three statistics on the left describe the national research run.</desc>
<style>
text{{font-family:Arial,Helvetica,sans-serif}} .label{{font-family:'Courier New',monospace;letter-spacing:1px;font-weight:700}}
.growth{{opacity:0}} @media (prefers-reduced-motion:no-preference){{
.base{{animation:swap 12s infinite}}.growth{{animation:swap 12s -6s infinite}}
@keyframes swap{{0%,46%{{opacity:1}}50%,96%{{opacity:0}}100%{{opacity:1}}}}
}}</style>
<defs><linearGradient id="fade"><stop stop-color="#091c25"/><stop offset=".23" stop-color="#091c25" stop-opacity="0"/></linearGradient></defs>
<rect width="1360" height="500" fill="#091c25"/>
<g transform="translate(560)">{land}<g class="base">{frame(0)}</g><g class="growth">{frame(3)}</g>
<rect width="800" height="500" fill="url(#fade)" pointer-events="none"/></g>
<g fill="#effdfb" transform="translate(52 0)">
<g transform="translate(17 60)" fill="#82faca"><path fill-rule="evenodd" d="M0 24Q-19 5-19-3A19 19 0 1 1 19-3Q19 5 0 24ZM-3-13H3V-6H10V0H3V7H-3V0H-10V-6H-3Z"/></g>
<text x="56" y="67" fill="#8feecf" class="label" font-size="19">SOUTH KOREA  /  SPATIAL ANALYSIS</text>
<g font-size="76" font-weight="700" letter-spacing="-3.5"><text y="181">Dental Location</text><text y="260">Explorer<tspan fill="#83ffce">.</tspan></text></g>
<text y="319" fill="#adc9cd" font-size="25">Where would a new practice draw demand?</text>
<path d="M0 365H530" stroke="#365059"/>
<g font-size="35" font-weight="700"><text y="421">14,407</text><text x="183" y="421">10,401</text><text x="368" y="421">2.73M</text></g>
<g font-size="18" fill="#aac9cd"><text y="451">Candidate sites</text><text x="183" y="451">Market groups</text><text x="368" y="451">Resident origins</text></g>
</g></svg>
"""
