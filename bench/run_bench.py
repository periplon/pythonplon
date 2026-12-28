#!/usr/bin/env python3
"""Measure pythonplon against CPython on pure-Python kernels.

Each kernel runs in a fresh process; median of N runs (default 3) is reported.
Usage: python3 bench/run_bench.py [--runs N] [--only SUBSTR] [--bin PATH]
"""
import argparse, os, statistics, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

KERNELS = [
    ("fib(27)", "bench_fib(27)"),
    ("sum_loop(5000000)", "bench_sum_loop(5000000)"),
    ("list(600000)", "bench_list(600000)"),
    ("dict(300000)", "bench_dict(300000)"),
    ("str(200000)", "bench_str(200000)"),
    ("class(300000)", "bench_class(300000)"),
    ("sort(300000)", "bench_sort(300000)"),
]

def run_once(cmd, timeout):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    dt = time.perf_counter() - t0
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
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
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()
    src = open(os.path.join(HERE, "benchmarks.py")).read()
    rows = []
    for label, expr in KERNELS:
        if args.only and args.only not in label:
            continue
        program = src + f"\nprint({expr})\n"
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(program)
            path = f.name
        try:
            py_t, py_out = median_time([sys.executable, path], args.runs, args.timeout)
            pl_t, pl_out = median_time([args.bin, path], args.runs, args.timeout)
        finally:
            os.unlink(path)
        ok = "ok" if py_out == pl_out else f"MISMATCH py={py_out!r} pl={pl_out!r}"
        rows.append((label, py_t, pl_t, ok))
        print(f"{label:20s} cpython={py_t*1000:8.1f}ms  pythonplon={pl_t*1000:8.1f}ms  ratio={pl_t/py_t:6.1f}x  {ok}", flush=True)
    ok_all = all(r[3] == "ok" for r in rows)
    print("SUMMARY", "outputs match" if ok_all else "OUTPUT MISMATCH")
    return 0 if ok_all else 1

if __name__ == "__main__":
    sys.exit(main())
