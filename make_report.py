#!/usr/bin/env python3
"""Builds report.html from the pack + flags.csv.   python make_report.py <pack_folder>"""
import sys, numpy as np, pandas as pd
import ridgeline_check as rc

pack = sys.argv[1]
stn, raw, GPS = rc.load_pack(pack)
D = {s: rc.fix_timeline(s, d, GPS[s]) for s, d in raw.items()}
idx, M, Tl, Pl, z = rc.build_net(stn, D)
F = pd.read_csv("flags.csv")
N = 6048

# ---- chart: S04 minus other stations (height-adjusted) against sunshine, three periods
g = M["ghi_wm2"]["S04"]
r = (Tl["S04"] - rc.others_median(Tl, "S04"))
bins = [-1, 5, 200, 400, 600, 800, 1200]; mid = [0, 100, 300, 500, 700, 900]
per = {"1–14 Mar": (r.index < "2025-03-15"), "15 Mar–4 Apr": ((r.index >= "2025-03-15") & (r.index < "2025-04-05")), "5–11 Apr": (r.index >= "2025-04-05")}
col = {"1–14 Mar": "#777", "15 Mar–4 Apr": "#c4783f", "5–11 Apr": "#8a3b12"}
W, H, L, B, T = 560, 190, 40, 26, 10; lo, hi = -1, 6
X = lambda v: L + (W - L - 70) * v / 950
Y = lambda v: T + (H - T - B) * (hi - v) / (hi - lo)
grid = "".join(f'<line x1="{L}" x2="{W-70}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="g"/><text x="{L-5}" y="{Y(v)+3:.1f}" text-anchor="end">{v:+d}</text>' for v in (0, 2, 4, 6))
xt = "".join(f'<text x="{X(v):.0f}" y="{H-14}" text-anchor="middle">{v}</text>' for v in (0, 200, 400, 600, 800))
lines = ""
for k, m_ in per.items():
    sel = pd.DataFrame({"r": r[m_], "b": pd.cut(g[m_], bins, labels=mid)}).dropna()
    y = sel.groupby("b", observed=True).r.mean()
    pts = " ".join(f"{X(float(i)):.1f},{Y(v):.1f}" for i, v in y.items())
    lines += f'<polyline points="{pts}" fill="none" stroke="{col[k]}" stroke-width="2"/>'
    lines += f'<text x="{X(float(y.index[-1]))+6:.1f}" y="{Y(y.iloc[-1])+3:.1f}" style="fill:{col[k]};font-weight:700">{k}</text>'
svg = f'''<svg viewBox="0 0 {W} {H}" width="100%" class="chart">{grid}{lines}{xt}
<text x="{(L+W-70)/2:.0f}" y="{H+2}" text-anchor="middle">sunshine at the station, W/m²</text></svg>'''

# ---- status matrix
chans = [("temp_c", "Temp"), ("rh_pct", "Humid."), ("pressure_hpa", "Press."), ("wind_kmh", "Wind"), ("rain_mm", "Rain"), ("ghi_wm2", "Sun")]
cell = {(s, c): ("ok", "") for s in stn.index for c, _ in chans}
def put(s, c, st, txt):
    if (s, c) in cell and ["ok", "fix", "dbt", "out"].index(st) >= ["ok", "fix", "dbt", "out"].index(cell[(s, c)][0]):
        cell[(s, c)] = (st, txt)
put("S02", "pressure_hpa", "fix", "+6.5 hPa step 21 Mar")
put("S03", "temp_c", "out", "3½ days stuck + 4 error codes")
put("S04", "temp_c", "dbt", "daytime too warm since ~19 Mar")
put("S04", "rain_mm", "out", "blocked 29 Mar–2 Apr")
put("S05", "rh_pct", "out", "3½ days over 100 %")
for c, _ in chans: put("S06", c, "fix", "clock 6 h slow")
put("S07", "wind_kmh", "fix", "reads ÷3.6 since 26 Mar")
for c, _ in chans: put("S08", c, "fix", "")
cls = {"ok": "ok", "fix": "fix", "dbt": "dbt", "out": "out"}
sym = {"ok": "✓", "fix": "fix", "dbt": "?", "out": "✗"}
rows = ""
for s in stn.index:
    tds = "".join(f'<td class="c {cls[cell[(s,c)][0]]}">{sym[cell[(s,c)][0]]}</td>' for c, _ in chans)
    tail = {"S01": "Clean. Cold and windy because it is the highest site.",
            "S02": "Pressure board swap left a 6.5 hPa jump; subtract it.",
            "S03": "Temperature sensor failing: lost 80 h, four error readings.",
            "S04": "Rain gauge was blocked; temperature runs warm in sun.",
            "S05": "Humidity sensor stuck for 3½ days. Install sheet latitude is wrong.",
            "S06": "Clock reset to local time (6 h slow) after battery swap; fixable.",
            "S07": "New anemometer reads in m/s; multiply by 3.6.",
            "S08": "35 h outage (16–18 Mar) to leave out; last day of the file is a repeat to delete."}[s]
    rows += f'<tr><td class="st"><b>{s}</b> {stn.name[s]}</td>{tds}<td class="tl">{tail}</td></tr>'
head = "".join(f"<th>{n}</th>" for _, n in chans)

html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Ridgeline network health – week before the spring summary</title>
<style>
@page {{ size: A4; margin: 14mm 15mm; }}
body {{ font: 10.2pt/1.42 Georgia, "Times New Roman", serif; color:#1c1c1c; margin:0; }}
h1 {{ font: 700 17pt/1.15 Georgia, serif; margin:0 0 3px; }}
h2 {{ font: 700 10pt Helvetica, Arial, sans-serif; letter-spacing:.06em; text-transform:uppercase; color:#8a3b12; margin:14px 0 4px; }}
.sub {{ color:#555; font:9pt Helvetica,Arial,sans-serif; margin-bottom:8px; }}
.ans {{ border-left:4px solid #8a3b12; padding:2px 0 2px 10px; margin:8px 0 6px; }}
.ans p {{ margin:2px 0; }}
table {{ border-collapse:collapse; width:100%; font:8.6pt Helvetica,Arial,sans-serif; }}
th {{ font-weight:600; color:#555; text-align:center; padding:2px 3px; border-bottom:1px solid #999; }}
td {{ padding:3px 4px; border-bottom:1px solid #e4e0d8; }}
td.c {{ text-align:center; width:34px; font-weight:700; }}
td.st {{ white-space:nowrap; }} td.tl {{ color:#444; }}
.ok {{ color:#2f6b3a; }} .fix {{ background:#f3e6b8; color:#5a4500; font-weight:600; }}
.dbt {{ background:#f0c9a8; color:#6b2a00; }} .out {{ background:#d9d4cc; color:#333; }}
.key {{ font:8.3pt Helvetica,Arial,sans-serif; color:#444; margin:5px 0 0; }}
.key b {{ padding:0 5px; }}
.chart text {{ font:7.5pt Helvetica,Arial,sans-serif; fill:#555; }}
.chart .g {{ stroke:#ddd; stroke-width:.6; }} .band {{ fill:#d6d3cc; }}
.chart .s4 {{ fill:none; stroke:#8a3b12; stroke-width:1.8; }} .chart .s4t {{ fill:#8a3b12; font-weight:700; }}
.chart .mk {{ stroke:#333; stroke-dasharray:3 2; stroke-width:.8; }} .chart .mkt {{ fill:#333; }}
.pg {{ page-break-after:always; }}
ul {{ margin:3px 0 3px 16px; padding:0; }} li {{ margin:2px 0; }}
.small {{ font:8.3pt Helvetica,Arial,sans-serif; color:#555; }}
.two td {{ border:0; vertical-align:top; font:10pt/1.4 Georgia,serif; padding:0 8px 0 0; }}
</style></head><body>
<div class="pg">
<h1>Ridgeline network: what to trust, where to go</h1>
<div class="sub">Six weeks of data, 1 March – 11 April 2025, 8 stations. For Monday’s decisions by the network coordinator.</div>
<div class="ans"><p><b>For the spring summary:</b> use S01 in full. Use S02, S06 and S07 after the simple fixes listed below. Leave out the marked gaps at S03, S04, S05 and S08, and do not quote S04 daytime temperatures until its sensor is checked.</p>
<p><b>For the technician:</b> send them to <b>S04, Foothills Community Garden</b>, to check the temperature shield.</p></div>
<h2>1 · Which data is good enough</h2>
<table><tr><th style="text-align:left">Station</th>{head}<th style="text-align:left">What happened</th></tr>{rows}</table>
<div class="key"><b class="ok">✓</b> use as is &nbsp;<b class="fix">fix</b> use after the stated correction &nbsp;<b class="dbt">?</b> correction uncertain, do not quote &nbsp;<b class="out">✗</b> leave out (the checker lists exact times in flags.csv)</div>
<h2>What to do with the fixes</h2>
<ul>
<li><b>S06:</b> every reading after 24 March 16:00 UTC is stamped 6 hours early (the logger restarted on local time). Add 6 hours; nothing else is wrong. The GPS receiver and the daily sunshine curve both show the same 6 hours.</li>
<li><b>S02:</b> subtract 6.5 hPa from pressure after 21 March 17:20 UTC (the swapped board reads high).</li>
<li><b>S07:</b> multiply wind speed by 3.6 after 26 March 15:40 UTC; the new anemometer reports metres per second. This is the best-fitting explanation, not a proven one.</li>
<li><b>S04 rain:</b> the gauge was blocked from 29 March until it was cleared on 2 April. The 33 mm that appears in 20 minutes on 2 April is the stored water; it is a fair total for the whole blocked spell (neighbours caught about 31 mm) but says nothing about when it fell.</li>
<li><b>S05:</b> the install sheet says latitude 39.57; its GPS says 39.754. Correct the sheet.</li>
</ul>
<div class="small">Day-to-day rain at the other stations, all sunshine readings and all pressure and wind direction readings not mentioned above passed every check.</div>
</div>
<div>
<h1>The visit: S04, Foothills Community Garden</h1>
<div class="sub">One hour, one station, next week.</div>
<h2>Why S04</h2>
<p>Until 14 March S04 sat about 1 °C above its neighbours whatever the sunshine. After the fence and the shield’s post were repainted on 15 March it began reading warmer, and only when the sun is out: about 2–3 °C warm in full sun in late March, nearer 5 °C in April. At night it still agrees. Each line below is one period; the more sun, the bigger the gap.</p>
{svg}
<div class="small">S04 temperature minus the median of the other stations (allowing for height), °C, averaged by sunshine level.</div>
<table class="two" style="margin-top:8px"><tr><td style="width:50%">
<h2>What to do on site</h2>
<ul><li><b>First (5 min):</b> look at the shield: is the fresh paint glossy and bright? Is it casting or reflecting sunlight onto the sensor? Are the louvres clogged or the shield tilted?</li>
<li>Hold a second thermometer, shaded, next to the sensor around midday and compare the two readings.</li>
<li>If the sensor reads high: move the shield off the repainted post (or matt-paint it) and re-check after 20 minutes.</li>
<li>Photograph the mount; note the time and both readings.</li></ul></td>
<td><h2>Why not S03 (second best)</h2>
<p>S03’s temperature sensor is failing too, but its damage is small and already visible: 3½ days lost and four obvious error codes, which we can simply leave out. S04’s fault is silent: the numbers look plausible, cover half the period, and would pull the spring average up unnoticed. If a second visit is possible, go to S03 and swap the temperature sensor.</p></td></tr></table>
<h2>What we are least sure of</h2>
<p>The S04 warm bias is measured against neighbours at different heights, so its size (±1 °C) is an estimate. The shield is the likeliest cause, not a proven one. The reference thermometer reading on site settles it.</p>
<div class="small" style="margin-top:6px">Method: flags.csv, produced by <i>ridgeline_check.py</i>, lists every problem with exact times and evidence. The volunteers’ notebook was read afterwards for context only.</div>
</div></body></html>'''
open("report.html", "w", encoding="utf-8").write(html)
print("report.html written")
