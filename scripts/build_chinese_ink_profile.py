#!/usr/bin/env python3
"""
Builds the Museum-Grade Chinese Ink-Wash Architectural Scroll with TRUE Two-Pass
Artist Choreography:
  Pass 1 (0.22 -> 5.02s): Crisp dark ink architectural linework ONLY (extracted via
          SVG feComponentTransfer + multiply/screen blend) revealed tightly right at
          the moving split-tine fountain pen nib as it traces 7 real landmarks
          (Huizhou roofs -> arched bridge -> flying-eave hall -> octagonal pagoda ->
          left skyscrapers -> central courtyards -> right skyscrapers -> city gate &
          right bridge) with genuine airborne pen-lifts between structures!
  Pass 2 (4.65 -> 5.95s): Soft translucent ink-wash mist, distant mountains & water
          reflections bloom softly over the dry ink linework!
  Pass 3 (5.42 -> 7.18s): Pen hops to the bottom-right Xuan paper and live-signs
          `yeman` stroke-by-stroke (0.0px Blink main-thread lock).

Zero external Python dependencies (Python 3 stdlib only, GitHub Actions ready).
"""

import base64
import json
import math
import os
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generate as g  # reuse exact v17 fountain-pen & signature geometry


def load_contributions(json_path=None):
    if json_path and Path(json_path).exists():
        data = json.loads(Path(json_path).read_text(encoding="utf-8"))
        cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        return cal["totalContributions"], cal["weeks"]

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("No local contributions JSON and no GITHUB_TOKEN set.")

    query = {
        "query": """
        query {
          user(login: "yemanl") {
            contributionsCollection {
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays { date contributionCount weekday }
                }
              }
            }
          }
        }
        """
    }
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(query).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "yeman-chinese-ink-builder",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], cal["weeks"]


def build_contrib_horizon_path(weeks, x0=44.0, x1=524.0, base_y=518.0, max_h=14.0):
    w52 = weeks[-52:] if len(weeks) >= 52 else weeks
    vals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in w52]
    max_v = max(vals) or 1
    n = len(vals)
    pts = [(x0 + (x1 - x0) * (i / max(1, n - 1)), base_y - ((v / max_v) ** 0.72) * max_h) for i, v in enumerate(vals)]
    cmds = [f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for i in range(1, len(pts) - 1):
        mx = (pts[i][0] + pts[i + 1][0]) * 0.5
        my = (pts[i][1] + pts[i + 1][1]) * 0.5
        cmds.append(f"Q{pts[i][0]:.1f},{pts[i][1]:.1f} {mx:.1f},{my:.1f}")
    cmds.append(f"L{pts[-1][0]:.1f},{pts[-1][1]:.1f}")
    line_d = " ".join(cmds)
    area_d = line_d + f" L{x1:.1f},{base_y:.1f} L{x0:.1f},{base_y:.1f} Z"
    return line_d, area_d


def sample_polyline(points, samples_per_seg=10):
    """Smooth quadratic-midpoint polyline with cumulative arc length for exact nib tracking."""
    pts = []
    cum = 0.0
    prev = None
    # Build smooth SVG path string & sample along it
    if len(points) < 2:
        return [], "", 0.0
    # Dense linear-smoothed curve via quadratic midpoints
    cmds = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    segs = []  # (p0, ctrl, p1)
    if len(points) == 2:
        mid = ((points[0][0] + points[1][0]) * 0.5, (points[0][1] + points[1][1]) * 0.5)
        segs.append((points[0], mid, points[1]))
        cmds.append(f"L{points[1][0]:.1f},{points[1][1]:.1f}")
    else:
        cur = points[0]
        for i in range(1, len(points) - 1):
            ctrl = points[i]
            nxt = ((points[i][0] + points[i + 1][0]) * 0.5, (points[i][1] + points[i + 1][1]) * 0.5)
            segs.append((cur, ctrl, nxt))
            cmds.append(f"Q{ctrl[0]:.1f},{ctrl[1]:.1f} {nxt[0]:.1f},{nxt[1]:.1f}")
            cur = nxt
        last = points[-1]
        mid = ((cur[0] + last[0]) * 0.5, (cur[1] + last[1]) * 0.5)
        segs.append((cur, mid, last))
        cmds.append(f"L{last[0]:.1f},{last[1]:.1f}")

    for p0, c, p1 in segs:
        for k in range(samples_per_seg + 1):
            if pts and k == 0:
                continue
            t = k / samples_per_seg
            mt = 1.0 - t
            x = mt * mt * p0[0] + 2 * mt * t * c[0] + t * t * p1[0]
            y = mt * mt * p0[1] + 2 * mt * t * c[1] + t * t * p1[1]
            dx = 2 * mt * (c[0] - p0[0]) + 2 * t * (p1[0] - c[0])
            dy = 2 * mt * (c[1] - p0[1]) + 2 * t * (p1[1] - c[1])
            mag = math.hypot(dx, dy) or 1.0
            if prev is not None:
                cum += math.hypot(x - prev[0], y - prev[1])
            pts.append((x, y, dx / mag, dy / mag, cum))
            prev = (x, y)
    return pts, " ".join(cmds), cum


def point_at_frac(pts, total_len, frac):
    target = max(0.0, min(1.0, frac)) * total_len
    lo, hi = 0, len(pts) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if pts[mid][4] <= target:
            lo = mid
        else:
            hi = mid
    a, b = pts[lo], pts[hi]
    span = max(b[4] - a[4], 1e-6)
    u = max(0.0, min(1.0, (target - a[4]) / span))
    return (
        a[0] + (b[0] - a[0]) * u,
        a[1] + (b[1] - a[1]) * u,
        a[2] + (b[2] - a[2]) * u,
        a[3] + (b[3] - a[3]) * u,
    )


def build_chinese_ink_svg(total_contribs, weeks, plate_path: Path, theme="light", uid="cnl"):
    is_dark = (theme == "dark")
    plate_b64 = base64.b64encode(plate_path.read_bytes()).decode("ascii")

    if not is_dark:
        bg = "#F3EFE4"
        ink = "#1D1B18"
        muted = "#706B60"
        faint = "#C8C2B5"
        border = "rgba(29, 27, 24, 0.09)"
        accent = "#B93829"
        blend_mode = "multiply"
        # Pure High-Pass Architectural Fine-Line Sketch Filter (ZERO crushed black blobs!)
        # Formula: 1.0 + 2.4*(orig - blur) -> pure white on clouds/solid shadows, crisp delicate ink ONLY on fine architectural edges!
        ink_filter_markup = f"""    <filter id="{uid}-ink-only" color-interpolation-filters="sRGB">
      <feColorMatrix type="saturate" values="0" result="g" />
      <feGaussianBlur in="g" stdDeviation="2.4" result="b" />
      <feComposite in="g" in2="b" operator="arithmetic" k1="0" k2="2.45" k3="-2.45" k4="1.0" result="hp" />
      <!-- Lift darkest ink floor softly to airy sumi-charcoal (~0.18) so sketch never looks harsh or heavy -->
      <feComponentTransfer in="hp">
        <feFuncR type="linear" slope="0.82" intercept="0.18" />
        <feFuncG type="linear" slope="0.82" intercept="0.18" />
        <feFuncB type="linear" slope="0.82" intercept="0.18" />
      </feComponentTransfer>
    </filter>"""
    else:
        bg = "#141519"
        ink = "#ECE7DC"
        muted = "#8F8D88"
        faint = "#32343D"
        border = "rgba(236, 231, 220, 0.09)"
        accent = "#CF4A38"
        blend_mode = "screen"
        # Dark-Mode High-Pass Silver-Line Sketch Filter (premultiplied-alpha safe: k4=1.0 preserves alpha=1, then invert!)
        ink_filter_markup = f"""    <filter id="{uid}-ink-only" color-interpolation-filters="sRGB">
      <feColorMatrix type="saturate" values="0" result="g" />
      <feGaussianBlur in="g" stdDeviation="2.4" result="b" />
      <feComposite in="g" in2="b" operator="arithmetic" k1="0" k2="-2.45" k3="2.45" k4="1.0" result="hp" />
      <feComponentTransfer in="hp">
        <feFuncR type="linear" slope="-0.88" intercept="0.88" />
        <feFuncG type="linear" slope="-0.86" intercept="0.86" />
        <feFuncB type="linear" slope="-0.80" intercept="0.80" />
      </feComponentTransfer>
    </filter>"""

    # ═══════════════════════════════════════════════════════════════════════════
    # 7 COORDINATE-EXACT ARCHITECTURAL SKETCH STROKES (measured from 1000x562 grid!)
    # Each landmark is drawn tightly right under the fountain pen nib, with real
    # airborne pen-lifts between structures!
    # ═══════════════════════════════════════════════════════════════════════════
    raw_landmarks = [
        # 1. Left Waterfront Huizhou Gables, Curved Eaves & Stone Dock
        (0.22, 0.86, 56, [
            (62, 372), (112, 344), (168, 386), (222, 358), (266, 380),
            (258, 430), (195, 434), (125, 412), (82, 405),
        ]),
        # 2. Left Arched Stone Bridge (pen literally traces the bridge arch!)
        (0.95, 1.26, 36, [
            (274, 398), (305, 382), (336, 374), (366, 384), (394, 402),
            (370, 412), (334, 392), (288, 412),
        ]),
        # 3. Grand 3-Tier Flying-Eave Pavilion (重檐大殿) & Left Courtyard Roofs
        (1.36, 1.92, 46, [
            (253, 230), (222, 266), (290, 266), (210, 286), (298, 286),
            (200, 306), (304, 306), (242, 330), (176, 326), (114, 314), (66, 318),
        ]),
        # 4. Octagonal Pagoda (八角古塔) + Left Towering Modern Skyscrapers
        (2.02, 2.72, 54, [
            (356, 312), (356, 224), (340, 250), (372, 262), (340, 282), (372, 294),
            (318, 220), (318, 134), (334, 178), (384, 172), (386, 256),
            (454, 210), (454, 272), (274, 194), (188, 214), (102, 228),
        ]),
        # 5. Central Water-Town Horse-Head Walls, Boat & Octagonal Garden Pavilion
        (2.82, 3.58, 58, [
            (396, 366), (446, 344), (496, 360), (546, 304), (588, 354),
            (646, 348), (718, 342), (754, 368), (682, 410), (586, 422),
            (484, 416), (414, 402),
        ]),
        # 6. Right Modernist Skyline (金茂大厦 + 环球金融中心 + 陆家嘴塔群)
        (3.68, 4.30, 56, [
            (568, 238), (604, 178), (604, 268), (654, 160), (656, 268),
            (742, 184), (742, 272), (702, 224), (656, 292), (595, 296),
        ]),
        # 7. Right City Gate Watchtower (城楼), Right Arched Stone Bridge & Far-Right Pavilion
        (4.40, 5.04, 54, [
            (804, 276), (882, 276), (798, 304), (892, 304), (842, 344),
            (766, 386), (822, 362), (878, 392), (906, 356), (940, 326),
        ]),
    ]

    landmarks = []
    for t0, t1, sw, raw_pts in raw_landmarks:
        pts, d, clen = sample_polyline(raw_pts, samples_per_seg=8)
        landmarks.append({
            "t0": t0, "t1": t1, "sw": sw, "pts": pts, "d": d, "len": clen,
            "start": pts[0][:2], "end": pts[-1][:2],
        })

    # Real 52-week contribution horizon waveform (subtle bottom-left archival mark)
    horizon_line_d, horizon_area_d = build_contrib_horizon_path(weeks, x0=44.0, x1=524.0, base_y=516.0, max_h=14.0)

    # v17 `yeman` signature cleanly placed in open bottom-right Xuan paper (NO "野" seal!)
    sig_strokes = g.prepare_strokes()
    sig_tx, sig_ty, sig_scale = 682.0, 446.0, 0.50

    # Master Timeline (total = 13.60s seamless loop):
    #   0.00 -> 0.22s : Pen touches down on left waterfront
    #   0.22 -> 5.04s : Pen draws all 7 architectural landmarks stroke-by-stroke (pure dark ink linework ONLY!)
    #   4.65 -> 5.95s : Soft translucent ink-wash clouds, distant mountains & water reflections bloom over the ink lines!
    #   5.04 -> 5.42s : Graceful airborne arc to bottom-right Xuan paper
    #   5.42 -> 7.18s : Live calligraphic `yeman` fountain-pen signature (0.0px Blink main-thread sync!)
    #   7.18 -> 7.62s : Pen lifts gracefully away
    #   7.62 -> 12.85s: 5.2s serene gallery stillness
    #   12.85-> 13.50s: Soft fade & loop reset
    t_sk_start = landmarks[0]["t0"]        # 0.22s
    t_sk_end = landmarks[-1]["t1"]         # 5.04s
    t_wash_start = 4.60                    # soft watercolor mist blooms right as linework nears completion!
    t_wash_end = 5.95
    t_sig_base = 5.42
    sig_time_scale = 0.72
    t_sig_end = t_sig_base + (2.71 - 0.26) * sig_time_scale  # ~7.18s
    t_pen_exit = t_sig_end + 0.44                            # ~7.62s
    total = 13.60

    def eval_combined_pen(t):
        # 1. Touchdown at first landmark
        s0 = landmarks[0]["start"]
        if t < t_sk_start:
            u = g.smoothstep(t / max(t_sk_start - 0.03, 1e-6))
            lift = 1.0 - u
            op = g.smoothstep(min(1.0, t / 0.12))
            return (s0[0] + 20 * lift, s0[1] - 26 * lift, 10 * lift, 1 + 0.09 * lift, 1 + 0.09 * lift, op, lift, 0.35 * (1 - lift), 2.8 * (1 - lift), 0.7 * (1 - lift))

        # 2. Sketching the 7 landmarks + authentic airborne hops between them!
        for i, lm in enumerate(landmarks):
            if t <= lm["t1"]:
                u = (t - lm["t0"]) / max(lm["t1"] - lm["t0"], 1e-6)
                f = g.smoothstep(u) * 0.25 + u * 0.75
                x, y, tx, ty = point_at_frac(lm["pts"], lm["len"], f)
                rot = max(-15.0, min(15.0, tx * 8.5 - ty * 7.5))
                press = 0.42 + 0.48 * max(0.0, ty)
                return (x, y, rot, 1 + 0.035 * press, 1 - 0.04 * press, 1.0, 0.0, press, 4.0 * press, 0.85)
            # Check hop to next landmark
            if i + 1 < len(landmarks) and t < landmarks[i + 1]["t0"]:
                nxt = landmarks[i + 1]
                u = (t - lm["t1"]) / max(nxt["t0"] - lm["t1"], 1e-6)
                su = g.smoothstep(u)
                lift = math.sin(math.pi * u)
                ex, ey = lm["end"]
                nx, ny = nxt["start"]
                x = ex + (nx - ex) * su
                y = ey + (ny - ey) * su - 22.0 * lift
                sc = 1.0 + 0.09 * lift
                return (x, y, -10.0 * lift, sc, sc, 1.0, lift, 0.0, 0.0, 0.0)

        # 3. Airborne hop from right pavilion -> bottom-right `yeman` signature!
        sig_s0 = sig_strokes[0]["start"]
        sx0 = sig_tx + sig_s0[0] * sig_scale
        sy0 = sig_ty + sig_s0[1] * sig_scale
        if t < t_sig_base:
            u = min(1.0, (t - t_sk_end) / max(t_sig_base - 0.03 - t_sk_end, 1e-6))
            su = g.smoothstep(u)
            lift = math.sin(math.pi * u)
            ex, ey = landmarks[-1]["end"]
            sc = 1.0 + 0.12 * lift
            return (ex + (sx0 - ex) * su, ey + (sy0 - ey) * su - 36.0 * lift, -12.0 * lift, sc, sc, 1.0, lift, 0.0, 0.0, 0.0)

        # 4. Live calligraphic `yeman` signature!
        if t <= t_pen_exit:
            sig_local_t = 0.26 + (t - t_sig_base) / sig_time_scale
            px, py, rot, scx, scy, op, lift, press, tine, gl, dip = g.eval_pen_pose(sig_local_t, sig_strokes)
            return (sig_tx + px * sig_scale, sig_ty + (py + dip) * sig_scale, rot, scx * 0.92, scy * 0.92, op, lift, press, tine, gl)

        return (sx0 + 210, sy0 - 24, 14.0, 0.95, 0.95, 0.0, 1.0, 0.0, 0.0, 0.0)

    # Sample timestamps (~55ms steps for silky smooth Blink main-thread lock!)
    ts = set()
    k = 0
    while True:
        t = round(k * 0.055, 4)
        if t >= t_pen_exit:
            break
        ts.add(t)
        k += 1
    for lm in landmarks:
        ts.add(round(max(0.0, lm["t0"] - 0.002), 4))
        ts.add(round(lm["t0"], 4))
        ts.add(round(lm["t1"], 4))
    for b in (0.0, t_wash_start, t_wash_end, t_sig_base - 0.002, t_sig_base, t_sig_end, t_pen_exit, total - 0.75, total - 0.14, total):
        ts.add(round(max(0.0, b), 4))
    ts_sorted = sorted(ts)

    rules = []
    p_fs = ((total - 0.75) / total) * 100.0
    p_fe = ((total - 0.14) / total) * 100.0
    p_sk0 = (t_sk_start / total) * 100.0
    p_sk1 = (t_sk_end / total) * 100.0
    p_w0 = (t_wash_start / total) * 100.0
    p_w1 = (t_wash_end / total) * 100.0

    # 1. Per-landmark tight nib-tip reveal masks (`pathLength="100"`) — exact sync with pen nib!
    lm_mask_paths = []
    for idx, lm in enumerate(landmarks):
        p0 = (lm["t0"] / total) * 100.0
        p1 = (lm["t1"] / total) * 100.0
        # Slight curve-matched dash reveal matching `eval_combined_pen` (`smoothstep*0.25 + linear*0.75`)
        lm_mask_paths.append(
            f'        <path class="{uid}-lm{idx}" pathLength="100" d="{lm["d"]}" fill="none" stroke="#ffffff" stroke-width="{lm["sw"]}" stroke-linecap="round" stroke-linejoin="round" />'
        )
        rules.append(f"""
    .{uid}-lm{idx} {{
      stroke-dasharray: 100; stroke-dashoffset: 100; opacity: 0;
      animation: {uid}-lmk{idx} {total:.2f}s linear infinite;
    }}
    @keyframes {uid}-lmk{idx} {{
      0%, {max(0.0, p0 - 0.04):.3f}% {{ stroke-dashoffset: 100; opacity: 0; }}
      {p0:.3f}% {{ stroke-dashoffset: 100; opacity: 1; }}
      {p1:.3f}%, {p_fs:.3f}% {{ stroke-dashoffset: 0; opacity: 1; }}
      {p_fe:.3f}%, 100% {{ stroke-dashoffset: 0; opacity: 0; }}
    }}""")

    # 2. Pass 2 Soft Ink-Wash & Mist Bloom (blooms cleanly AFTER pen finishes drawing the ink linework!)
    rules.append(f"""
    .{uid}-line-wrap {{
      opacity: 1;
      animation: {uid}-lw {total:.2f}s ease-out infinite;
    }}
    @keyframes {uid}-lw {{
      0%, {p_w0 + 3.0:.3f}% {{ opacity: 1; }}
      {p_w1 + 1.5:.3f}%, {p_fe:.3f}% {{ opacity: 0; }}
      100% {{ opacity: 1; }}
    }}
    .{uid}-wash-layer {{
      opacity: 0;
      animation: {uid}-wl {total:.2f}s ease-out infinite;
    }}
    @keyframes {uid}-wl {{
      0%, {p_w0:.3f}% {{ opacity: 0; }}
      {p_w1:.3f}%, {p_fs:.3f}% {{ opacity: 1; }}
      {p_fe:.3f}%, 100% {{ opacity: 0; }}
    }}
    .{uid}-hz-line {{
      stroke-dasharray: 100; stroke-dashoffset: 100; opacity: 0;
      animation: {uid}-hzl {total:.2f}s ease-out infinite;
    }}
    @keyframes {uid}-hzl {{
      0%, {max(0.0, p_sk0 - 0.05):.3f}% {{ stroke-dashoffset: 100; opacity: 0; }}
      {p_sk0:.3f}% {{ stroke-dashoffset: 100; opacity: 0.72; }}
      {p_sk1:.3f}%, {p_fs:.3f}% {{ stroke-dashoffset: 0; opacity: 0.72; }}
      {p_fe:.3f}%, 100% {{ stroke-dashoffset: 0; opacity: 0; }}
    }}
    .{uid}-hz-area {{
      opacity: 0;
      animation: {uid}-hza {total:.2f}s ease-out infinite;
    }}
    @keyframes {uid}-hza {{
      0%, {p_w0:.3f}% {{ opacity: 0; }}
      {p_w1:.3f}%, {p_fs:.3f}% {{ opacity: 1; }}
      {p_fe:.3f}%, 100% {{ opacity: 0; }}
    }}""")

    # 3. Live Calligraphic `yeman` Signature Masks
    for idx, st in enumerate(sig_strokes):
        dash = st["dash"]

        def make_sig_eval(st_=st):
            def _ev(t):
                if t < t_sig_base:
                    return (round(st_["dash"], 1), 0.0)
                local_t = 0.26 + (t - t_sig_base) / sig_time_scale
                off, vis = g.eval_stroke_offset(local_t, st_)
                op = 1.0 if vis else 0.0
                if t >= total - 0.75:
                    if t >= total - 0.14:
                        op, off = 0.0, st_["dash"]
                    else:
                        op *= 1.0 - g.smoothstep((t - (total - 0.75)) / 0.61)
                return (round(off, 1), round(op, 3))
            return _ev

        rules.append(f"""
    .{uid}-sm{idx} {{
      stroke-dasharray: {dash:.1f}; stroke-dashoffset: {dash:.1f}; opacity: 0;
      animation: {uid}-smk{idx} {total:.2f}s linear infinite;
    }}
    @keyframes {uid}-smk{idx} {{
{g.emit_step_keyframes(ts_sorted, total, make_sig_eval(), prop1="stroke-dashoffset")}
    }}""")

    # 4. Split-Tine Fountain Pen Animation (Blink main-thread locked!)
    pen_kf, sh_kf, ao_kf, tl_kf, tr_kf, gl_kf = [], [], [], [], [], []
    for t in ts_sorted:
        pct = (t / total) * 100.0
        px, py, rot, sx, sy, op, lift, press, tine, gl = eval_combined_pen(t)
        sh_dx, sh_dy = 4.2 + lift * 16.0, 6.0 + lift * 22.0
        sh_sc = 0.92 + lift * 0.20 + press * 0.06
        sh_op = op * (0.42 - lift * 0.24 + press * 0.14)
        ao_op = op * (1.0 - lift) * (0.28 + press * 0.44)
        ao_sc = 0.75 + press * 0.50
        ls = 0.01 * (t / total)
        pen_kf.append(f"      {pct:.3f}% {{ transform: translate({px:.1f}px, {py:.1f}px) rotate({rot:.1f}deg) scale({sx:.3f}, {sy:.3f}); opacity: {op:.3f}; letter-spacing: {ls:.4f}px; }}")
        sh_kf.append(f"      {pct:.3f}% {{ transform: translate({px + sh_dx:.1f}px, {py + sh_dy:.1f}px) rotate({rot * 0.85:.1f}deg) scale({sh_sc:.3f}); opacity: {sh_op:.3f}; letter-spacing: {ls:.4f}px; }}")
        ao_kf.append(f"      {pct:.3f}% {{ transform: translate({px:.1f}px, {py:.1f}px) scale({ao_sc:.3f}); opacity: {ao_op:.3f}; letter-spacing: {ls:.4f}px; }}")
        tl_kf.append(f"      {pct:.3f}% {{ transform: rotate({tine:.2f}deg); letter-spacing: {ls:.4f}px; }}")
        tr_kf.append(f"      {pct:.3f}% {{ transform: rotate({-tine:.2f}deg); letter-spacing: {ls:.4f}px; }}")
        gl_kf.append(f"      {pct:.3f}% {{ opacity: {gl:.3f}; }}")

    rules.append(f"""
    .{uid}-pen {{ opacity: 0; animation: {uid}-p {total:.2f}s linear infinite; }}
    @keyframes {uid}-p {{
{chr(10).join(pen_kf)}
    }}
    .{uid}-sh {{ opacity: 0; animation: {uid}-s {total:.2f}s linear infinite; }}
    @keyframes {uid}-s {{
{chr(10).join(sh_kf)}
    }}
    .{uid}-ao {{ opacity: 0; animation: {uid}-a {total:.2f}s linear infinite; }}
    @keyframes {uid}-a {{
{chr(10).join(ao_kf)}
    }}
    .{uid}-tl {{ animation: {uid}-tlk {total:.2f}s linear infinite; }}
    @keyframes {uid}-tlk {{
{chr(10).join(tl_kf)}
    }}
    .{uid}-tr {{ animation: {uid}-trk {total:.2f}s linear infinite; }}
    @keyframes {uid}-trk {{
{chr(10).join(tr_kf)}
    }}
    .{uid}-gl {{ opacity: 0; animation: {uid}-glk {total:.2f}s linear infinite; }}
    @keyframes {uid}-glk {{
{chr(10).join(gl_kf)}
    }}
    .{uid}-pulse {{ animation: {uid}-pl 3.2s ease-in-out infinite; }}
    @keyframes {uid}-pl {{ 0%, 100% {{ opacity: 0.50; }} 50% {{ opacity: 1; }} }}
    .{uid}-mono {{
      font-family: ui-monospace, 'SFMono-Regular', Menlo, Monaco, Consolas, monospace;
      font-size: 9.8px; letter-spacing: 0.14em; fill: {muted};
    }}
    @media (prefers-reduced-motion: reduce) {{
      .{uid}-pen, .{uid}-sh, .{uid}-ao {{ display: none !important; }}
      .{uid}-wash-layer, .{uid}-hz-line, .{uid}-hz-area, .{uid}-sm0, .{uid}-sm1, .{uid}-sm2, [class^="{uid}-lm"] {{
        animation: none !important; stroke-dashoffset: 0 !important; opacity: 1 !important;
      }}
    }}""")

    sig_mask_defs, sig_main_paths = [], []
    for idx, st in enumerate(sig_strokes):
        sig_mask_defs.append(f"""    <mask id="{uid}-m{idx}" maskUnits="userSpaceOnUse" x="0" y="0" width="600" height="200">
      <path class="{uid}-sm{idx}" fill="none" stroke="#ffffff" stroke-width="{st['mask_w']:.1f}" stroke-linecap="round" stroke-linejoin="round" d="{st['center_d']}" />
    </mask>""")
        sig_main_paths.append(f'      <path fill="{ink}" mask="url(#{uid}-m{idx})" d="{st["ribbon_d"]}" />')

    data_uri = f"data:image/jpeg;base64,{plate_b64}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1000 562" width="1000" height="562" role="img" aria-label="yeman — Chinese Ink and Wash Architectural Scroll ({total_contribs:,} commits)">
  <title>yeman — Chinese Ink &amp; Wash Architectural Skyline ({total_contribs:,} commits)</title>
  <defs>
    <clipPath id="{uid}-card">
      <rect x="0" y="0" width="1000" height="562" rx="16" />
    </clipPath>
    <!-- Single Embedded Museum Painting Plate (reused for Linework Pass & Wash Pass — zero duplication!) -->
    <image id="{uid}-plate" x="0" y="0" width="1000" height="562" preserveAspectRatio="xMidYMid slice"
           href="{data_uri}" xlink:href="{data_uri}" />
    <!-- Pass 1 Filter: High-Pass Fine-Line Architectural Sketch Extraction (airy delicate lines, ZERO dark blobs!) -->
{ink_filter_markup}
    <!-- Tight Nib-Edge Mask Feather (crisp 3px hand-drawn edge, NO 265px blurry slideshow curtain!) -->
    <filter id="{uid}-nib-edge" x="-4%" y="-4%" width="108%" height="108%">
      <feTurbulence type="fractalNoise" baseFrequency="0.065" numOctaves="2" seed="11" result="n"/>
      <feDisplacementMap in="SourceGraphic" in2="n" scale="5.5" xChannelSelector="R" yChannelSelector="G" result="d"/>
      <feGaussianBlur in="d" stdDeviation="2.2" />
    </filter>
    <!-- Dynamic Tight Nib-Tracking Reveal Mask across all 7 Real Landmarks! -->
    <mask id="{uid}-line-mask" maskUnits="userSpaceOnUse" x="0" y="0" width="1000" height="562">
      <rect x="0" y="0" width="1000" height="562" fill="#000000" />
      <g filter="url(#{uid}-nib-edge)">
{chr(10).join(lm_mask_paths)}
      </g>
    </mask>
    <linearGradient id="{uid}-hz-grad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{ink}" stop-opacity="{0.14 if not is_dark else 0.22}" />
      <stop offset="100%" stop-color="{ink}" stop-opacity="0" />
    </linearGradient>
{g.pen_defs_markup(uid, dark=is_dark)}
{chr(10).join(sig_mask_defs)}
  </defs>

  <style><![CDATA[
    svg {{ shape-rendering: geometricPrecision; }}
{"".join(rules)}
  ]]></style>

  <g clip-path="url(#{uid}-card)">
    <!-- Archival Warm Xuan Paper / Moonlit Obsidian Silk Ground -->
    <rect x="0" y="0" width="1000" height="562" fill="{bg}" />

    <!-- PASS 1 · Pure Carbon-Ink Architectural Linework (drawn live right under the moving nib!) -->
    <g class="{uid}-line-wrap" mask="url(#{uid}-line-mask)" style="mix-blend-mode: {blend_mode};">
      <use href="#{uid}-plate" xlink:href="#{uid}-plate" filter="url(#{uid}-ink-only)" />
    </g>

    <!-- PASS 2 · Translucent Ink-Wash Clouds, Misty Mountains & Water Reflections (bloom softly after ink dries!) -->
    <g class="{uid}-wash-layer">
      <use href="#{uid}-plate" xlink:href="#{uid}-plate" />
    </g>

    <!-- Delicate Archival Corner Registration Crop Marks -->
    <g stroke="{faint}" stroke-width="0.75" opacity="0.65">
      <line x1="20" y1="28" x2="32" y2="28" /><line x1="26" y1="22" x2="26" y2="34" />
      <line x1="968" y1="28" x2="980" y2="28" /><line x1="974" y1="22" x2="974" y2="34" />
      <line x1="20" y1="534" x2="32" y2="534" /><line x1="26" y1="528" x2="26" y2="540" />
      <line x1="968" y1="534" x2="980" y2="534" /><line x1="974" y1="528" x2="974" y2="540" />
    </g>

    <!-- Header Archival Colophon -->
    <circle class="{uid}-pulse" cx="48" cy="34" r="3.1" fill="{accent}" />
    <text class="{uid}-mono" x="60" y="37.5">YEMAN · {total_contribs:,} COMMITS</text>
    <text class="{uid}-mono" x="954" y="37.5" text-anchor="end">52 WEEKS · INK &amp; WASH</text>

    <!-- Whisper-Subtle Real 52-Week Contribution Horizon Waveform -->
    <g>
      <path class="{uid}-hz-area" d="{horizon_area_d}" fill="url(#{uid}-hz-grad)" />
      <path class="{uid}-hz-line" pathLength="100" d="{horizon_line_d}" fill="none" stroke="{ink}" stroke-width="0.90" stroke-linecap="round" stroke-linejoin="round" />
      <line x1="44" y1="516.5" x2="524" y2="516.5" stroke="{faint}" stroke-width="0.65" opacity="0.6" />
    </g>
    <text class="{uid}-mono" x="44" y="534">JAN — DEC · GITHUB.COM/YEMANL</text>

    <!-- PASS 3 · Live Calligraphic `yeman` Fountain-Pen Signature (clean, zero seal clutter!) -->
    <g transform="translate({sig_tx:.1f}, {sig_ty:.1f}) scale({sig_scale:.3f})">
{chr(10).join(sig_main_paths)}
    </g>

    <!-- Split-Tine Luxury Fountain Pen -->
    <g class="{uid}-sh">
{g.pen_cast_shadow_markup(uid)}
    </g>
    <g class="{uid}-ao">
{g.pen_contact_ao_markup(uid, dark=is_dark)}
    </g>
    <g class="{uid}-pen">
{g.pen_body_markup(uid, ink_color=ink)}
    </g>
  </g>

  <rect x="0.5" y="0.5" width="999" height="561" rx="15.5" fill="none" stroke="{border}" />
</svg>
"""


def main():
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/gh-chinese-v2")
    plates_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else (HERE / "plates")
    json_src = sys.argv[3] if len(sys.argv) > 3 else "/tmp/yeman-contribs.json"
    out_dir.mkdir(parents=True, exist_ok=True)

    light_plate = plates_dir / "plate-light.jpg"
    dark_plate = plates_dir / "plate-dark.jpg"
    total_contribs, weeks = load_contributions(json_src if Path(json_src).exists() else None)
    light_svg = build_chinese_ink_svg(total_contribs, weeks, light_plate, theme="light", uid="cnl")
    dark_svg = build_chinese_ink_svg(total_contribs, weeks, dark_plate, theme="dark", uid="cnd")

    (out_dir / "scroll-light.svg").write_text(light_svg, encoding="utf-8")
    (out_dir / "scroll-dark.svg").write_text(dark_svg, encoding="utf-8")

    if str(out_dir).startswith("/tmp"):
        preview = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><style>
body {{ margin: 0; padding: 20px; background: #E6E3DC; display: flex; flex-direction: column; gap: 18px; align-items: center; }}
.box {{ width: 960px; border-radius: 16px; overflow: hidden; box-shadow: 0 18px 48px rgba(0,0,0,0.12); }}
.box svg {{ display: block; width: 100%; height: auto; }}
</style></head><body>
<div class="box">{light_svg}</div>
<div class="box">{dark_svg}</div>
</body></html>"""
        (out_dir / "preview.html").write_text(preview, encoding="utf-8")

    print(f"Built Two-Pass Chinese Ink Scroll: light={len(light_svg)//1024}KB, dark={len(dark_svg)//1024}KB -> {out_dir}")


if __name__ == "__main__":
    main()
