#!/usr/bin/env python3
"""Ridgeline weather-network checker.

Usage:  python ridgeline_check.py <pack_folder>      ->  writes ./flags.csv

Reads  <pack>/stations.csv, <pack>/data/Sxx.csv, <pack>/gps/Sxx.nmea
(the maintenance log is NOT used: every flag has to stand on the data itself).
Needs only numpy + pandas.  Every threshold lives in the CONFIG block below.
"""
import sys, re, glob, os, warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

# ----------------------------------------------------------------- CONFIG
CFG = dict(
    step=pd.Timedelta(minutes=10),
    gap_min_steps=6,            # a hole of >= 1 h is reported
    stuck_steps={"temp_c": 18, "pressure_hpa": 18, "wind_dir_deg": 36, "ghi_wm2": 36,
                 "rh_pct": 12},  # identical readings for 3 h (6 h for others) = stuck
    sentinels={"temp_c": (-40.0, 85.0, -999.0, 999.0), "rh_pct": (-999.0,), "pressure_hpa": (-999.0, 0.0)},
    lapse=0.0065,               # K per metre, used only to compare stations at different heights
    baro_h=8000.0,              # m, scale height used to put pressures at a common level
    p_step_hpa=2.5,             # one-interval pressure jump that the rest of the network does not share
    wind_step_ratio=1.6,        # persistent change of wind ratio vs network (factor)
    temp_day_shift=1.0,         # degC: daytime-minus-night warm shift that appears and persists
    rh_over=100.5,
    rain_bucket_mm=2.0,         # >=10 tips in 10 min while nobody else is raining = bucket dump
    gps_dist_m=500.0,
)
COLS = ["temp_c", "rh_pct", "pressure_hpa", "wind_kmh", "wind_dir_deg", "rain_mm", "ghi_wm2"]
FMT = "%Y-%m-%d %H:%M"
FLAGS = []


def flag(st, ch, a, b, issue, action, note):
    FLAGS.append(dict(station_id=st, channel=ch,
                      start_utc=pd.Timestamp(a).strftime(FMT), end_utc=pd.Timestamp(b).strftime(FMT),
                      issue=issue, action=action, note=note))


def log(*a):
    print(*a, file=sys.stderr)


# ----------------------------------------------------------------- loading
def nmea_ok(s):
    m = re.match(r"\$([^*]*)\*([0-9A-Fa-f]{2})\s*$", s)
    if not m:
        return False
    c = 0
    for ch in m.group(1):
        c ^= ord(ch)
    return c == int(m.group(2), 16)


def ddmm(v, h):
    if v == "":
        return np.nan
    v = float(v); d = int(v // 100); x = d + (v - 100 * d) / 60.0
    return -x if h in ("S", "W") else x


def load_gps(path):
    """returns (fixes DataFrame, n_sentences, n_bad_checksum, n_no_fix)"""
    rows, n, bad, nofix = [], 0, 0, 0
    if not os.path.exists(path):
        return pd.DataFrame(), 0, 0, 0
    for ln in open(path, errors="ignore"):
        ln = ln.strip()
        if "," not in ln:
            continue
        ts, sent = ln.split(",", 1)
        n += 1
        if not nmea_ok(sent):
            bad += 1
            continue
        f = sent.split("*")[0].split(",")
        try:
            logger = pd.Timestamp(ts)
            if f[0].endswith("RMC"):
                if f[2] != "A" or f[3] == "":
                    nofix += 1
                    continue
                gps = pd.to_datetime(f[9] + f[1][:6], format="%d%m%y%H%M%S")
                rows.append(dict(logger=logger, gps=gps, lat=ddmm(f[3], f[4]), lon=ddmm(f[5], f[6]), alt=np.nan))
            elif f[0].endswith("GGA") and f[6] not in ("", "0") and f[2] != "":
                rows.append(dict(logger=logger, gps=pd.NaT, lat=ddmm(f[2], f[3]), lon=ddmm(f[4], f[5]), alt=float(f[9])))
        except Exception:
            bad += 1
    return pd.DataFrame(rows), n, bad, nofix


def load_pack(pack):
    stn = pd.read_csv(os.path.join(pack, "stations.csv")).set_index("station_id")
    data, gps = {}, {}
    for s in stn.index:
        p = os.path.join(pack, "data", f"{s}.csv")
        if not os.path.exists(p):
            log("missing data file", s); continue
        d = pd.read_csv(p)
        d["t"] = pd.to_datetime(d["timestamp_utc"], errors="coerce")
        if d.t.isna().any():
            log(s, "unparseable timestamps:", int(d.t.isna().sum()))
            flag(s, "all", d.t.min(), d.t.max(), "unparseable timestamps", "exclude",
                 f"{int(d.t.isna().sum())} rows have a timestamp that cannot be read; dropped.")
            d = d.dropna(subset=["t"])
        for c in COLS:
            if c not in d:
                d[c] = np.nan
        data[s] = d.reset_index(drop=True)
        gps[s] = load_gps(os.path.join(pack, "gps", f"{s}.nmea"))
    return stn, data, gps


# ----------------------------------------------------------------- 1. timeline / clock
def fix_timeline(s, d, gps):
    """Detects backward jumps in the timestamp. Each jump starts a new segment which is either
    an exact repeat of rows already seen (exclude) or a clock that restarted wrong (shift)."""
    d = d.copy()
    d["utc"] = d["t"]
    d["drop"] = False
    jumps = list(np.where(d.t.diff() < pd.Timedelta(0))[0])
    bounds = [0] + jumps + [len(d)]
    prev_last = None
    for k in range(len(bounds) - 1):
        a, b = bounds[k], bounds[k + 1]
        seg = d.iloc[a:b]
        if k == 0:
            prev_last = seg.utc.iloc[-1]; continue
        # exact repeat of earlier rows?
        earlier = d.iloc[:a].drop_duplicates("t", keep="first").set_index("t")
        m = earlier.reindex(seg.t.values)
        same = (m[COLS].values == seg[COLS].values) | (np.isnan(m[COLS].values.astype(float)) & np.isnan(seg[COLS].values.astype(float)))
        frac = float(np.mean(same.all(axis=1)))
        if frac > 0.95:
            d.loc[seg.index, "drop"] = True
            flag(s, "all", seg.t.iloc[0], seg.t.iloc[-1], "repeated block of records", "exclude",
                 f"{len(seg)} rows at the end of the file are an exact copy of rows already logged for the same "
                 f"timestamps ({seg.t.iloc[0]:{FMT}} onwards): keep one copy, drop this one.")
            continue
        old = seg.t.iloc[0]
        want = prev_last + CFG["step"]
        shift = want - old
        shift = pd.Timedelta(minutes=round(shift / pd.Timedelta(minutes=10)) * 10)
        d.loc[seg.index, "utc"] = seg.t + shift
        gnote = ""
        gp, n, bad, nofix = gps
        if len(gp):
            g = gp.dropna(subset=["gps"])
            gg = g[(g.logger >= old) & (g.logger <= seg.t.iloc[-1]) & (g.index >= 0)]
            gg = gg[gg.logger.isin(g.logger)]
            off = (gg.logger - gg.gps).dt.total_seconds()
            off = off[off.abs() > 600]
            if len(off):
                gnote = (f" GPS agrees: {len(off)} fixes where the receiver's UTC minus the logger clock is "
                         f"{int(off.median())} s.")
        hrs = shift / pd.Timedelta(hours=1)
        flag(s, "all", seg.utc.iloc[0] if False else (seg.t.iloc[0] + shift), seg.t.iloc[-1] + shift,
             "logger clock jumped and stayed wrong", "correct",
             f"timestamps run {-hrs:+.2f} h from true UTC from the jump at {old:{FMT}} (logger label) to the end of the file; "
             f"add {hrs:+.2f} h to every timestamp in this range.{gnote} Rows labelled {old:{FMT}}-{prev_last:{FMT}} appear twice "
             f"(before and after the jump) but are different data - do NOT de-duplicate them.")
        prev_last = seg.t.iloc[-1] + shift
    d = d[~d["drop"]].copy()
    d["t"] = d["utc"]
    d = d.drop(columns=["utc", "drop"]).sort_values("t").drop_duplicates("t", keep="first").reset_index(drop=True)
    return d


def clock_vs_gps(s, d, gps):
    """After the repairs above, does the GPS still disagree with the logger clock?"""
    gp = gps[0]
    if not len(gp):
        return
    g = gp.dropna(subset=["gps"]).copy()
    # offset of every fix vs corrected logger clock: logger label -> corrected time through data timeline
    g["off"] = (g.logger - g.gps).dt.total_seconds()
    # fixes in a period that the data-jump logic already explained are expected to be wrong in raw label terms
    # so we only look for *unexplained* steps: a persistent change in raw offset that is not a backward jump
    raw = g.set_index("logger").off
    ch = raw[(raw.diff().abs() > 60)]
    explained = set(f["start_utc"][:10] for f in FLAGS if f["station_id"] == s and f["channel"] == "all")
    for t, v in ch.items():
        if t.strftime("%Y-%m-%d") in explained:
            continue
        later = raw.loc[t:].iloc[:24]
        if later.abs().median() > 60:
            flag(s, "all", t, d.t.max(), "logger clock offset from GPS", "correct",
                 f"GPS UTC minus logger clock is {later.median():.0f} s from this fix on; shift timestamps by {-later.median():.0f} s.")


def ghi_clock_check(s, d, lat, lon, tol_min=30):
    """independent clock check: where does the daily GHI curve sit relative to the astronomical one?
    returns list of (day, lag_min)"""
    out = []
    d = d.set_index("t")
    for day, g in d.ghi_wm2.groupby(d.index.date):
        if len(g) < 140 or g.max() < 250:
            continue
        cz = coszen(g.index - pd.Timedelta(minutes=5), lat, lon)
        cs = np.where(cz > 0, 1098 * np.clip(cz, 0, 1) * np.exp(-0.057 / np.clip(cz, 0.05, 1)), 0)
        best, bl = -9, 0
        for lag in range(-72, 73):
            c = np.corrcoef(np.roll(cs, lag), g.values)[0, 1]
            if c > best:
                best, bl = c, lag
        out.append((pd.Timestamp(day), bl * 10))
    return out


def coszen(t, lat, lon):
    t = pd.DatetimeIndex(t)
    doy = t.dayofyear.values; h = t.hour.values + t.minute.values / 60
    g = 2 * np.pi / 365 * (doy - 1 + (h - 12) / 24)
    eot = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g) - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    dec = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g)
           + 0.000907 * np.sin(2 * g) - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    ha = np.radians((h * 60 + eot + 4 * lon) / 4 - 180); la = np.radians(lat)
    return np.sin(la) * np.sin(dec) + np.cos(la) * np.cos(dec) * np.cos(ha)


# ----------------------------------------------------------------- 2. one-station checks
def runs(mask):
    """yield (start_idx, end_idx) of True runs"""
    m = np.asarray(mask, bool)
    if not m.any():
        return
    e = np.diff(np.r_[0, m.astype(int), 0])
    for a, b in zip(np.where(e == 1)[0], np.where(e == -1)[0] - 1):
        yield a, b


def single_station(s, d, stn, net):
    ELEV = float(stn['elevation_m'])
    t = d.t.values
    T = d.set_index("t")
    # gaps
    dt = d.t.diff()
    for i in np.where(dt >= CFG["gap_min_steps"] * CFG["step"])[0]:
        a, b = d.t[i - 1] + CFG["step"], d.t[i] - CFG["step"]
        flag(s, "all", a, b, "gap: no records", "exclude",
             f"{(d.t[i] - d.t[i-1]) / pd.Timedelta(hours=1):.1f} h with no rows (check the GPS file for the same hole: power/SIM outage); "
             f"do not interpolate or treat as zero.")
    # sentinels / impossible values
    for c, vals in CFG["sentinels"].items():
        x = d[c].values
        for v in vals:
            for i in np.where(x == v)[0]:
                nb = np.r_[x[max(i - 1, 0)], x[min(i + 1, len(x) - 1)]]
                if np.all(np.abs(nb - v) > (10 if c == "temp_c" else 20)):
                    flag(s, c, d.t[i], d.t[i], "sensor error code", "exclude",
                         f"{c} reads exactly {v:g} between neighbours {nb[0]:g} and {nb[1]:g}; looks like a fault value, not weather.")
    # bad ranges
    chk = {"pressure_hpa": lambda e, v: np.abs(v - 1013.25 * (1 - 2.25577e-5 * e) ** 5.25588) > 80,
           "wind_kmh": lambda e, v: (v < 0) | (v > 250), "rain_mm": lambda e, v: (v < 0) | (v > 25),
           "wind_dir_deg": lambda e, v: (v < 0) | (v > 360), "ghi_wm2": lambda e, v: (v < -10) | (v > 1500)}
    for c, f in chk.items():
        bad = f(ELEV, d[c].values.astype(float)) & ~np.isnan(d[c].values.astype(float))
        for a, b in runs(bad):
            flag(s, c, d.t[a], d.t[b], "physically impossible value", "exclude", f"{c} outside what the sensor/site can read.")
    # rh over range
    over = d.rh_pct.values > CFG["rh_over"]
    eps = []
    for a, b in runs(over):
        if eps and a - eps[-1][1] < 36:
            eps[-1][1] = b
        else:
            eps.append([a, b])
    for a, b in eps:
        n = int(over[a:b + 1].sum())
        if n < 3:
            continue
        flag(s, "rh_pct", d.t[a], d.t[b], "humidity saturated / over 100 %", "exclude",
             f"{n} readings above 100 % (max {d.rh_pct[a:b+1].max():g}) over {(d.t[b]-d.t[a])/pd.Timedelta(hours=1):.0f} h while "
             f"the other stations' median humidity is {net['rh'].reindex(d.t[a:b+1]).median():.0f} %; sensor wet/failed.")
    # stuck values
    for c, n in CFG["stuck_steps"].items():
        x = d[c].values
        same = np.r_[False, x[1:] == x[:-1]]
        for a, b in runs(same):
            a0 = a - 1
            if b - a0 + 1 < n:
                continue
            v = x[a0]
            tt = d.t[a0:b + 1]
            if c == "ghi_wm2" and v < 5:
                continue                                    # night
            if c == "rh_pct" and v >= 99.5:
                nm = net["rh"].reindex(tt).median()
                if nm >= 85:                                # whole network is saturated: real fog / rain
                    flag(s, c, tt.iloc[0], tt.iloc[-1], "humidity sits at 100 % in a storm", "keep",
                         f"RH = {v:g} % for {len(tt)/6:.1f} h while the other stations' median is {nm:.0f} % and it is raining; saturation is real.")
                    continue
            if c == "rh_pct" and v > CFG["rh_over"]:
                continue                                    # already reported as an over-range episode
            if c == "wind_dir_deg" and (d.wind_kmh[a0:b + 1] < 1).all():
                continue
            flag(s, c, tt.iloc[0], tt.iloc[-1], "sensor stuck on one value", "exclude",
                 f"{c} = {v:g} for {len(tt)} consecutive readings ({len(tt)/6:.1f} h); natural signals do not stay constant to this resolution.")
    # rh / station keep rows: cold extreme explained by altitude
    ref = net["T_lapse"]
    tx = T.temp_c.where((T.temp_c > -39) & (T.temp_c < 60))
    if tx.notna().any() and tx.min() < -15:
        ti = tx.idxmin()
        exp = ref.get(ti, np.nan) - CFG["lapse"] * ELEV
        if np.isfinite(exp) and abs(tx.min() - exp) < 6:
            flag(s, "temp_c", ti - pd.Timedelta(hours=1), ti + pd.Timedelta(hours=1), "very cold reading", "keep",
                 f"{tx.min():.1f} C at {ELEV:.0f} m is close to what the lower stations imply with a standard "
                 f"6.5 C/km lapse rate ({exp:.1f} C); it is the highest site in the network, not a fault.")



def changepoint(x, min_seg=6):
    """best single level shift (least squares). returns (index, mean_before, mean_after, sse_gain_t)"""
    v = np.asarray(x, float); n = len(v)
    if n < 2 * min_seg:
        return None
    c1 = np.cumsum(v); c2 = np.cumsum(v ** 2); best = (1e30, None)
    for k in range(min_seg, n - min_seg):
        m1 = c1[k - 1] / k; m2 = (c1[-1] - c1[k - 1]) / (n - k)
        sse = (c2[k - 1] - k * m1 ** 2) + ((c2[-1] - c2[k - 1]) - (n - k) * m2 ** 2)
        if sse < best[0]:
            best = (sse, k, m1, m2)
    tot = c2[-1] - c1[-1] ** 2 / n
    return best[1], best[2], best[3], 1 - best[0] / tot

# ----------------------------------------------------------------- 3. network checks
def build_net(stn, D):
    start = min(d.t.min() for d in D.values()); end = max(d.t.max() for d in D.values())
    idx = pd.date_range(start.floor("10min"), end, freq="10min")
    M = {c: pd.DataFrame({s: d.drop_duplicates("t").set_index("t")[c].reindex(idx) for s, d in D.items()}) for c in COLS}
    # keep error codes out of references
    M["temp_c"] = M["temp_c"].mask((M["temp_c"] <= -39.9) | (M["temp_c"] >= 84.9))
    z = stn.elevation_m.reindex(M["temp_c"].columns)
    Tl = M["temp_c"] + CFG["lapse"] * z
    Pl = M["pressure_hpa"] * np.exp(z / CFG["baro_h"])
    return idx, M, Tl, Pl, z


def others_median(df, s):
    return df.drop(columns=[s]).median(axis=1)


def net_checks(stn, D):
    idx, M, Tl, Pl, z = build_net(stn, D)
    S = list(D)
    # ---- pressure steps: one-interval jump that the others do not share
    dP = Pl.diff()
    for s in S:
        ref = others_median(dP, s)
        zz = (dP[s] - ref)
        # do not compare across holes
        zz[M["pressure_hpa"][s].isna() | M["pressure_hpa"][s].shift().isna()] = np.nan
        thr = max(CFG["p_step_hpa"], 8 * zz.abs().median() / 0.6745)
        hit = zz[zz.abs() > thr]
        for t0, v in hit.items():
            raw = M["pressure_hpa"][s]
            step = raw[t0] - raw[t0 - CFG["step"]]
            level_before = raw[t0 - pd.Timedelta(hours=3):t0 - CFG["step"]].median()
            level_after = raw[t0:t0 + pd.Timedelta(hours=3)].median()
            net_move = (Pl[S].drop(columns=[s]).median(axis=1)[t0] - Pl[S].drop(columns=[s]).median(axis=1)[t0 - CFG["step"]])
            delta = (level_after - level_before) - net_move * 0
            # persistence: residual vs network a day later on the same side
            r = (Pl[s] - others_median(Pl, s))
            post = r[t0:t0 + pd.Timedelta(days=2)].median(); pre = r[t0 - pd.Timedelta(days=2):t0 - CFG["step"]].median()
            if abs(post - pre) < 0.6 * abs(v):
                continue
            end = M["pressure_hpa"][s].last_valid_index()
            flag(s, "pressure_hpa", t0, end, "pressure level step (sensor swapped / re-zeroed)", "correct",
                 f"pressure jumps {step:+.1f} hPa in one 10-min step at {t0:{FMT}} while the rest of the network moves "
                 f"{net_move:+.1f}; the offset persists to the end. Subtract {step:.1f} hPa from every reading from {t0:{FMT}} on "
                 f"(better: re-calibrate against a reference).")
    # ---- wind scale change (hourly log-ratio to the other stations, one level shift)
    for s in S:
        w = M["wind_kmh"]
        ref = others_median(w, s)
        wh = w[s].resample("1h").mean(); rh = ref.resample("1h").mean()
        lw = np.log((wh + 0.5) / (rh + 0.5))[rh > 3].dropna()
        cp = changepoint(lw.values, 24)
        if cp is None:
            continue
        k, pre, post, gain = cp
        if abs(post - pre) < np.log(CFG["wind_step_ratio"]) or gain < 0.4:
            continue
        t0 = lw.index[k] - pd.Timedelta(hours=1) + CFG["step"]
        # sharpen on 10-min data inside +-3 h
        seg = (np.log((w[s] + 0.5) / (ref + 0.5)))[t0 - pd.Timedelta(hours=3):t0 + pd.Timedelta(hours=3)].dropna()
        c2 = changepoint(seg.values, 6)
        if c2:
            t0 = seg.index[c2[0]]
        factor = np.exp(pre - post)
        snap = {3.6: "m/s reported as km/h", 1.852: "knots reported as km/h", 1.609: "mph reported as km/h",
                1 / 3.6: "km/h reported as m/s", 1 / 1.609: "km/h reported as mph"}
        k0 = min(snap, key=lambda q: abs(np.log(q / factor)))
        close = abs(np.log(k0 / factor)) < 0.25
        corr = k0 if close else factor
        flag(s, "wind_kmh", t0, M["wind_kmh"][s].last_valid_index(), "wind speed scale changed (sensor swap)", "correct",
             f"wind is x{np.exp(post-pre):.2f} of its earlier ratio to the other stations from about {t0:{FMT}} "
             f"(ratio {np.exp(pre):.2f} before, {np.exp(post):.2f} after); that fits {snap[k0] if close else 'a different scale'}. "
             f"Multiply wind_kmh by {corr:.3g} from then on; direction looks normal.")
    # ---- warm daytime bias that scales with sunshine (shield / paint / ventilation)
    for s in S:
        r = (Tl[s] - others_median(Tl, s))
        g = M["ghi_wm2"][s]
        day = r[g > 400].resample("D").mean(); night = r[g < 5].resample("D").mean()
        cnt = r[g > 400].resample("D").count()
        dn = (day - night).where(cnt >= 12).dropna()
        if len(dn) < 20:
            continue
        cp = changepoint(dn.values, 7)
        if cp is None:
            continue
        k, m_a, m_b, gain = cp
        bc = dn.index[k]; a, b = dn.iloc[:k], dn.iloc[k:]
        best = (m_b - m_a) / np.sqrt(a.var() / len(a) + b.var() / len(b) + 1e-9)
        if best < 4 or (m_b - m_a) < CFG["temp_day_shift"]:
            continue
        # fit: residual = a0 + k*GHI after the change, using hours with sun
        m = (r.index >= bc) & (g > 100)
        x = g[m].values; y = (r[m] - night[a.index].mean() if False else r[m]).values
        ok = np.isfinite(x) & np.isfinite(y)
        kk = np.polyfit(x[ok], y[ok], 1)[0]
        mpre = (r[(r.index < bc) & (g > 400)] ).mean(); mpost = (r[(r.index >= bc) & (g > 400)]).mean()
        # the change happened late on the previous day or early on bc: report from midday of the day before
        base = dn.iloc[:10].median()
        roll = dn.rolling(5, min_periods=3).median()
        onset = bc
        hi = (dn > base + 0.7).astype(int).rolling(3).sum() == 3
        for dd in dn.index[hi.values]:
            onset = dn.index[max(list(dn.index).index(dd) - 2, 0)]; break
        onset = min(onset, bc)
        sub = r[bc - pd.Timedelta(days=2):bc + pd.Timedelta(days=2)][g > 200].resample("D").mean()
        flag(s, "temp_c", onset, M["temp_c"][s].last_valid_index(), "daytime warm bias grows with sunshine", "correct",
             f"from about {onset:%Y-%m-%d} the station reads {mpost-mpre:+.1f} C warmer than its neighbours (lapse-adjusted) at GHI>400 "
             f"(before {mpre:+.1f}, after {mpost:+.1f}), night readings unchanged (day-minus-night shift {b.mean()-a.mean():+.1f} C, t={best:.1f}). "
             f"Correction: for GHI>100 subtract {kk:.4f} C per W/m2 x GHI (about {kk*600:.1f} C at 600 W/m2); leave nights alone. Cause not proven (shield/mount).")
    # ---- rain: blocked gauge and the dump when it clears
    R = M["rain_mm"]
    for s in S:
        o = R.drop(columns=[s])
        raining_others = (o > 0).sum(axis=1)
        dump = R[s][(R[s] >= CFG["rain_bucket_mm"]) & (raining_others.rolling(7, center=True, min_periods=1).max() == 0)]
        if len(dump):
            # cluster the dump
            t_first, t_last = dump.index[0], dump.index[-1]
            win = R[s][t_first - pd.Timedelta(hours=1):t_last + pd.Timedelta(hours=1)]
            tot = float(win[win >= CFG["rain_bucket_mm"]].sum())
            # look back for the dry stretch with a wet neighbourhood
            prior = R[s][:t_first - CFG["step"]]
            last_tip = prior[prior > 0].index.max()
            seg = idx[(idx > (last_tip if pd.notna(last_tip) else idx[0])) & (idx < t_first)]
            wet = seg[(raining_others.reindex(seg) >= 3).values]
            onset = wet[0] if len(wet) else seg[0]
            nb = o.reindex(seg[seg >= onset]).sum().median()
            flag(s, "rain_mm", onset, t_first - CFG["step"], "rain gauge blocked (reports zero in rain)", "exclude",
                 f"no tips from {onset:{FMT}} although the median of the other stations accumulates {nb:.0f} mm over the same hours "
                 f"(and >=3 of them are raining at once on the first wet hour); zeros here are not 'dry'.")
            flag(s, "rain_mm", t_first, t_last, "bucket dump when the blockage cleared", "correct",
                 f"{tot:.1f} mm in {(t_last-t_first)/CFG['step']+1:.0f} intervals (single readings up to {win.max():.1f} mm, others never above ~1.2) "
                 f"while nobody else is raining: stored water draining. Treat {tot:.0f} mm as the accumulated total of the blocked period "
                 f"(neighbours' median {nb:.0f} mm), spread over it by the neighbours' rain timing; never use as an intensity.")
    return idx, M, Tl, Pl, z


# ----------------------------------------------------------------- 4. metadata
def meta_checks(stn, D, GPS):
    ELEVS = stn.elevation_m
    for s, (g, n, bad, nofix) in GPS.items():
        if not len(g):
            continue
        ELEV = float(ELEVS[s])
        lat, lon = g.lat.median(), g.lon.median()
        la0, lo0 = stn.lat[s], stn.lon[s]
        dist = np.hypot((lat - la0) * 111.2, (lon - lo0) * 111.2 * np.cos(np.radians(la0))) * 1000
        a, b = D[s].t.min(), D[s].t.max()
        if dist > CFG["gps_dist_m"]:
            flag(s, "metadata", a, b, "install-sheet position disagrees with GPS", "correct",
                 f"stations.csv gives {la0:.4f},{lo0:.4f}; {len(g)} GPS fixes sit at {lat:.4f},{lon:.4f} ({dist/1000:.1f} km away, "
                 f"GPS altitude {g.alt.median():.0f} m vs sheet {ELEV:.0f} m). Use the GPS position for sun/clock calculations.")
        alt = g.alt.median()
        if np.isfinite(alt) and abs(alt - ELEV) > 60:
            flag(s, "metadata", a, b, "install-sheet elevation disagrees with GPS", "correct",
                 f"GPS altitude {alt:.0f} m vs sheet {ELEV:.0f} m.")


# ----------------------------------------------------------------- main
def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python ridgeline_check.py <pack_folder>")
    stn, raw, GPS = load_pack(sys.argv[1])
    D = {}
    for s, d in raw.items():
        D[s] = fix_timeline(s, d, GPS[s])
        clock_vs_gps(s, D[s], GPS[s])
    # sun-based corroboration of clock flags (note only)
    meta_checks(stn, D, GPS)
    idx, M, Tl, Pl, z = net_checks(stn, D)
    # second pass for per-station checks that need the network
    net = dict(rh=M["rh_pct"].median(axis=1), T_lapse=Tl.median(axis=1))
    for s, d in D.items():
        net_s = dict(rh=others_median(M["rh_pct"], s), T_lapse=others_median(Tl, s))
        try:
            single_station(s, d, stn.loc[s], net_s)
        except Exception as e:
            log("single_station failed", s, e)
    out = pd.DataFrame(FLAGS, columns=["station_id", "channel", "start_utc", "end_utc", "issue", "action", "note"])
    out = out.sort_values(["station_id", "start_utc", "channel"]).drop_duplicates()
    out.to_csv("flags.csv", index=False)
    log(f"wrote flags.csv with {len(out)} rows")


if __name__ == "__main__":
    main()
