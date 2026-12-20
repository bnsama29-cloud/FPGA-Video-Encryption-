"""USB power meter log -> watts per phase and energy per frame above idle (journal plan X1, optional).

    python -m system.baselines.meter_import meter_log.csv --phases sim_out/power/phases.json
    python -m system.baselines.meter_import meter_log.csv --phases phases.json --start "2026-12-20 10:15:02"
    python -m system.baselines.meter_import meter_log.csv --phases phases.json --offset -1.5 --trim 5

meter_log.csv: the CSV that the meter's PC program exports (FNIRSI FNB58 / FNB48, UM25C/UM34C through
rdumtool or the vendor tool, or any logger). The columns are found by name, case ignored: a time column
("time", "timestamp", "date", "elapsed"), and power ("power", "W"), or voltage ("volt", "V") and current ("curr", "A"),
from which power = V x I. Time may be a date and time (read as the local time of THIS computer, so run the
import on the PC that logged) or seconds since the log began; then give --start, the date and time at which
the log began.
phases.json: written on the board by software/system/board/power_load.py (idle, fpga, cpu; Unix times on the
board clock, which set_board_clock.py made equal to the laptop's). --offset adds seconds to the meter times if
the clocks still differ; --trim drops that many seconds at both ends of every phase (ramp up and down).
Output: mean and standard deviation of watts per phase, the samples used, and per encoding phase the energy
per frame in total and above idle (mJ/frame = (P_phase - P_idle) / fps x 1000). Put the watts into the
power_w / idle_power_w columns of software/system/baselines/power_template.csv for energy_table.py.
Writes <log>.power.json and .md next to the log.
"""
import argparse
import csv
import json
import statistics
from datetime import datetime
from pathlib import Path

TIME_KEYS, POWER_KEYS, VOLT_KEYS, CURR_KEYS = ("time", "timestamp", "date", "elapsed"), ("power", "(w)"), ("volt", "(v)"), \
    ("curr", "(a)")
DATE_FORMATS = ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S.%f", "%Y/%m/%d %H:%M:%S",
                "%d-%m-%Y %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%H:%M:%S.%f", "%H:%M:%S")


def _find(header, keys, exact=()):
    for i, h in enumerate(header):
        hl = h.strip().lower()
        if any(k in hl for k in keys) or hl in exact:
            return i
    return None


def parse_time(s, start=None):
    """Unix seconds of one time cell: seconds since start (needs start), or a date/time string."""
    s = s.strip()
    try:
        v = float(s)
        if start is None:
            raise ValueError("the meter log has relative times: give --start")
        return start + v
    except ValueError as e:
        if "--start" in str(e):
            raise
    for fmt in DATE_FORMATS:
        try:
            d = datetime.strptime(s, fmt)
            if d.year == 1900:                       # time of day only: take the date from --start or today
                base = datetime.fromtimestamp(start) if start else datetime.now()
                d = d.replace(year=base.year, month=base.month, day=base.day)
            return d.timestamp()
        except ValueError:
            continue
    return datetime.fromisoformat(s).timestamp()


def read_log(path, start=None, offset=0.0):
    """[(unix_time, watts)] from the meter CSV."""
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        rows = list(csv.reader(f))
    hi = next((i for i, r in enumerate(rows) if r and _find(r, TIME_KEYS, exact=("t", "s")) is not None), None)
    if hi is None:
        raise ValueError("no time column (time / timestamp / date / elapsed) in the meter log")
    header = rows[hi]
    ti = _find(header, TIME_KEYS, exact=("t", "s"))
    pi = _find(header, POWER_KEYS, exact=("w", "p"))
    vi = _find(header, VOLT_KEYS, exact=("v", "u"))
    ci = _find(header, CURR_KEYS, exact=("a", "i"))
    if pi is None and (vi is None or ci is None):
        raise ValueError(f"no power column and no voltage + current columns in {header}")
    out = []
    for r in rows[hi + 1:]:
        if len(r) <= max(x for x in (ti, pi, vi, ci) if x is not None):
            continue
        try:
            w = float(r[pi]) if pi is not None else float(r[vi]) * float(r[ci])
            out.append((parse_time(r[ti], start) + offset, w))
        except ValueError:
            continue
    if not out:
        raise ValueError("no readable samples in the meter log")
    return out


def per_phase(samples, phases, trim=5.0):
    res = {}
    for name, ph in phases.items():
        a, b = ph["start"] + trim, ph["end"] - trim
        ws = [w for t, w in samples if a <= t <= b]
        res[name] = dict(samples=len(ws), mean_w=round(statistics.mean(ws), 4) if ws else None,
                         std_w=round(statistics.stdev(ws), 4) if len(ws) > 1 else None, fps=ph.get("fps"))
    idle = res.get("idle", {}).get("mean_w")
    for name, r in res.items():
        if name == "idle" or not r["mean_w"] or not r["fps"]:
            continue
        r["mj_per_frame_total"] = round(r["mean_w"] / r["fps"] * 1e3, 3)
        if idle is not None:
            r["above_idle_w"] = round(r["mean_w"] - idle, 4)
            r["mj_per_frame_above_idle"] = round((r["mean_w"] - idle) / r["fps"] * 1e3, 3)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", type=Path)
    ap.add_argument("--phases", type=Path, required=True)
    ap.add_argument("--start", help="date and time the log began, if its times are relative seconds")
    ap.add_argument("--offset", type=float, default=0.0, help="seconds added to the meter's times")
    ap.add_argument("--trim", type=float, default=5.0)
    a = ap.parse_args(argv)
    start = parse_time(a.start) if a.start else None
    info = json.loads(a.phases.read_text())
    samples = read_log(a.log, start, a.offset)
    res = per_phase(samples, info["phases"], a.trim)
    if any(r["samples"] == 0 for r in res.values()):
        print("WARNING: a phase has no meter samples: the clocks differ (use --offset) or the log is too short. "
              f"Meter log covers {samples[0][0]:.0f}..{samples[-1][0]:.0f}, phases "
              f"{min(p['start'] for p in info['phases'].values()):.0f}..")
    md = [f"# Measured power: {a.log.name}", "", f"{info.get('size')} E{info.get('mode')}, {a.trim:g} s trimmed per "
          "phase edge.", "", "| Phase | Samples | Watts (mean ± sd) | fps | mJ/frame total | Above idle (W) | "
          "mJ/frame above idle |", "|---|---|---|---|---|---|---|"]
    for n, r in res.items():
        md.append(f"| {n} | {r['samples']} | {r['mean_w']} ± {r['std_w']} | {r['fps']} | "
                  f"{r.get('mj_per_frame_total', '-')} | {r.get('above_idle_w', '-')} | "
                  f"{r.get('mj_per_frame_above_idle', '-')} |")
    base = a.log.with_suffix("")
    Path(f"{base}.power.json").write_text(json.dumps(dict(source=str(a.log), phases_file=str(a.phases),
                                                          size=info.get("size"), mode=info.get("mode"),
                                                          trim_s=a.trim, offset_s=a.offset, phases=res), indent=1))
    Path(f"{base}.power.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
