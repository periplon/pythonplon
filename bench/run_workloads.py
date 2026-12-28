#!/usr/bin/env python3
"""Run realistic example workloads under CPython and pythonplon.

Each workload runs in a fresh process; median wall time of N runs is reported
and outputs must match byte-for-byte.
"""
import argparse, os, statistics, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def run_once(cmd, timeout):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    dt = time.perf_counter() - t0
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:500])
    return dt, r.stdout.strip()


def median_time(cmd, runs, timeout):
    times, outs = [], set()
    for _ in range(runs):
        dt, out = run_once(cmd, timeout)
        times.append(dt)
        outs.add(out)
    if len(outs) != 1:
        raise RuntimeError(f"nondeterministic output: {outs}")
    return statistics.median(times), next(iter(outs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", default="")
    ap.add_argument("--bin", default=os.path.join(ROOT, "pythonplon"))
    ap.add_argument("--timeout", type=float, default=180.0)
    args = ap.parse_args()
    import workloads
    src = open(os.path.join(HERE, "workloads.py")).read()
    names = [lbl for lbl, _ in workloads.WORKLOADS]
    for (label, expr), name in zip(workloads.WORKLOADS, names):
        if args.only and args.only not in label:
            continue
        program = src + f"\nprint(repr({expr}))\n"
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(program)
            path = f.name
        try:
            py_t, py_out = median_time([sys.executable, path], args.runs, args.timeout)
            pl_t, pl_out = median_time([args.bin, path], args.runs, args.timeout)
        finally:
            os.unlink(path)
        ok = "ok" if py_out == pl_out else f"MISMATCH py={py_out!r} pl={pl_out!r}"
        print(f"{label:30s} cpython={py_t*1000:8.1f}ms  pythonplon={pl_t*1000:8.1f}ms  ratio={pl_t/py_t:5.2f}x  {ok}", flush=True)
        if ok != "ok":
            return 1
    print("SUMMARY workloads match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
