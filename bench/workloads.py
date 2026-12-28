# Realistic Python workloads used alongside the kernel microbenchmarks.
# Each entrypoint is deterministic: outputs can be compared across CPython
# and pythonplon byte-for-byte.

import math
import csv
import io
import json
from collections import defaultdict


def _lcg(seed):
    state = [seed & 0xFFFFFFFF]
    def nxt():
        state[0] = (1664525 * state[0] + 1013904223) & 0xFFFFFFFF
        return state[0] / 4294967296.0
    return nxt


def ml_logistic(samples=1200, epochs=30):
    """Train a small logistic-regression model on synthetic data."""
    rnd = _lcg(12345)
    xs = []
    ys = []
    for i in range(samples):
        x0 = rnd() * 2.0 - 1.0
        x1 = rnd() * 2.0 - 1.0
        x2 = rnd() * 2.0 - 1.0
        # nonlinear-ish boundary with noise
        score = 1.4 * x0 - 0.9 * x1 + 0.6 * x2 + 0.4 * x0 * x1
        xs.append((x0, x1, x2))
        ys.append(1 if score > 0.0 else 0)
    w = [0.0, 0.0, 0.0]
    b = 0.0
    lr = 0.25
    n = float(len(xs))
    for epoch in range(epochs):
        dw0 = dw1 = dw2 = db = 0.0
        for i in range(len(xs)):
            x0, x1, x2 = xs[i]
            z = w[0] * x0 + w[1] * x1 + w[2] * x2 + b
            if z > 20.0:
                p = 1.0
            elif z < -20.0:
                p = 0.0
            else:
                p = 1.0 / (1.0 + math.exp(-z))
            diff = p - ys[i]
            dw0 += diff * x0
            dw1 += diff * x1
            dw2 += diff * x2
            db += diff
        w[0] -= lr * dw0 / n
        w[1] -= lr * dw1 / n
        w[2] -= lr * dw2 / n
        b -= lr * db / n
    correct = 0
    loss = 0.0
    for i in range(len(xs)):
        x0, x1, x2 = xs[i]
        z = w[0] * x0 + w[1] * x1 + w[2] * x2 + b
        if z > 20.0:
            p = 1.0
        elif z < -20.0:
            p = 0.0
        else:
            p = 1.0 / (1.0 + math.exp(-z))
        if (p >= 0.5) == (ys[i] == 1):
            correct += 1
        if p < 1e-12:
            p = 1e-12
        elif p > 1.0 - 1e-12:
            p = 1.0 - 1e-12
        loss -= ys[i] * math.log(p) + (1 - ys[i]) * math.log(1.0 - p)
    return round(w[0], 4), round(w[1], 4), round(w[2], 4), round(b, 4), correct, round(loss / n, 4)


def data_analysis(rows=12000):
    """Parse CSV text, aggregate by region/category, and compute summaries."""
    rnd = _lcg(777)
    regions = ["north", "south", "east", "west"]
    cats = ["books", "games", "tools", "food", "clothes"]
    buf = io.StringIO()
    wr = csv.writer(buf)
    wr.writerow(["id", "region", "category", "qty", "price"])
    for i in range(rows):
        r = regions[int(rnd() * 4)]
        c = cats[int(rnd() * 5)]
        qty = 1 + int(rnd() * 12)
        price = round(2.0 + rnd() * 98.0, 2)
        wr.writerow([i, r, c, qty, price])
    text = buf.getvalue()
    # Parse back through csv and aggregate.
    rd = csv.reader(io.StringIO(text))
    header = next(rd)
    totals = {}
    counts = {}
    regional = {}
    for row in rd:
        region = row[1]
        cat = row[2]
        qty = int(row[3])
        price = float(row[4])
        amount = qty * price
        key = (region, cat)
        totals[key] = totals.get(key, 0.0) + amount
        counts[region] = counts.get(region, 0) + qty
        regional[region] = regional.get(region, 0.0) + amount
    # Sort results deterministically and compute a few stats.
    ranked = sorted(totals.items(), key=lambda kv: (-round(kv[1], 2), kv[0][0], kv[0][1]))
    top = ranked[:5]
    by_region = sorted(regional.items())
    # median order value using a compact sorted list
    vals = sorted(v for _, v in totals.items())
    median = vals[len(vals) // 2] if vals else 0.0
    total_all = sum(regional.values())
    json_blob = json.dumps({"rows": rows, "total": round(total_all, 2),
                            "median": round(median, 2),
                            "top": [(k[0], k[1], round(v, 2)) for k, v in top],
                            "counts": counts})
    parsed = json.loads(json_blob)
    return (len(text), len(parsed["top"]), parsed["rows"],
            round(parsed["total"], 2), round(parsed["median"], 2),
            tuple((x[0], x[1], x[2]) for x in parsed["top"]),
            tuple(sorted(parsed["counts"].items())))


class Vec3:
    __slots__ = ("x", "y", "z")
    def __init__(self, x, y, z):
        self.x = x
        self.y = y
        self.z = z
    def __add__(self, o):
        return Vec3(self.x + o.x, self.y + o.y, self.z + o.z)
    def __sub__(self, o):
        return Vec3(self.x - o.x, self.y - o.y, self.z - o.z)
    def __mul__(self, s):
        return Vec3(self.x * s, self.y * s, self.z * s)
    def dot(self, o):
        return self.x * o.x + self.y * o.y + self.z * o.z
    def norm(self):
        return math.sqrt(self.dot(self))


def graphics_raytrace(width=54, height=32):
    """Small software ray tracer emitting a deterministic color checksum."""
    spheres = [
        (Vec3(0.0, 0.0, -5.0), 1.0, (0.9, 0.2, 0.2)),
        (Vec3(1.8, 0.2, -6.0), 0.8, (0.2, 0.8, 0.3)),
        (Vec3(-1.7, -0.3, -4.5), 0.6, (0.2, 0.3, 0.9)),
    ]
    light = Vec3(2.0, 4.0, -2.0)
    origin = Vec3(0.0, 0.0, 0.0)
    checksum = 0
    hits = 0
    for py in range(height):
        v = (1.0 - 2.0 * (py + 0.5) / height)
        for px in range(width):
            u = (2.0 * (px + 0.5) / width - 1.0) * width / height
            rd = Vec3(u, v, -1.0)
            best_t = 1e9
            best_i = -1
            for si in range(len(spheres)):
                c, r, _col = spheres[si]
                oc = origin - c
                bq = oc.dot(rd)
                cq = oc.dot(oc) - r * r
                disc = bq * bq - cq
                if disc > 0.0:
                    sq = math.sqrt(disc)
                    t = -bq - sq
                    if t > 0.1 and t < best_t:
                        best_t = t
                        best_i = si
            if best_i >= 0:
                hits += 1
                sph = spheres[best_i]
                hit = origin + rd * best_t
                n = hit - sph[0]
                inv = 1.0 / n.norm()
                n = n * inv
                l = light - hit
                l = l * (1.0 / l.norm())
                ndl = n.dot(l)
                shade = 0.15 + (0.85 * ndl if ndl > 0.0 else 0.0)
                col = sph[2]
                cr = int(max(0.0, min(1.0, col[0] * shade)) * 255.0)
                cg = int(max(0.0, min(1.0, col[1] * shade)) * 255.0)
                cb = int(max(0.0, min(1.0, col[2] * shade)) * 255.0)
                checksum = (checksum * 131 + cr * 65536 + cg * 256 + cb) & 0xFFFFFFFF
            else:
                checksum = (checksum * 131) & 0xFFFFFFFF
    return width, height, hits, checksum


def graphics_mandelbrot(width=120, height=90, max_iter=50):
    """Complex-arithmetic Mandelbrot render with an integer checksum."""
    checksum = 0
    inner = 0
    for py in range(height):
        ci = (py / height) * 2.4 - 1.2
        for px in range(width):
            cr = (px / width) * 3.2 - 2.2
            z = 0j
            c = complex(cr, ci)
            n = 0
            while n < max_iter and (z.real * z.real + z.imag * z.imag) < 4.0:
                z = z * z + c
                n += 1
            if n >= max_iter:
                inner += 1
            checksum = (checksum * 131 + n) & 0xFFFFFFFF
    return width, height, inner, checksum


def text_regex(lines=20000):
    """Parse generated log lines with regex and aggregate status codes/paths."""
    rnd = _lcg(4242)
    levels = ["INFO", "WARN", "ERROR", "DEBUG"]
    paths = ["/api/users", "/api/orders", "/api/items", "/health", "/login"]
    out = []
    for i in range(lines):
        lv = levels[int(rnd() * 4)]
        p = paths[int(rnd() * 5)]
        ms = 1 + int(rnd() * 250)
        out.append("%s %s request=%d latency=%dms status=%d" %
                   (lv, p, i, ms, 200 if lv != "ERROR" else 500))
    import re
    pat = re.compile(r"^(INFO|WARN|ERROR|DEBUG)\s+(\S+)\s+request=(\d+)\s+latency=(\d+)ms\s+status=(\d+)$")
    by_level = {}
    by_path = {}
    latency_sum = 0
    errors = 0
    latencies = []
    for line in out:
        m = pat.match(line)
        if m is None:
            continue
        lv, p, req, lat, status = m.groups()
        lat_i = int(lat)
        latency_sum += lat_i
        latencies.append(lat_i)
        by_level[lv] = by_level.get(lv, 0) + 1
        by_path[p] = by_path.get(p, 0) + 1
        if int(status) >= 500:
            errors += 1
    latencies.sort()
    p95 = latencies[int(len(latencies) * 0.95)] if latencies else 0
    return (len(out), round(latency_sum / len(out), 3), p95, errors,
            tuple(sorted(by_level.items())), tuple(sorted(by_path.items())))


WORKLOADS = [
    ("ml_logistic(1200,30)", "ml_logistic(1200, 30)"),
    ("data_analysis(12000)", "data_analysis(12000)"),
    ("graphics_raytrace(54,32)", "graphics_raytrace(54, 32)"),
    ("graphics_mandelbrot(120,90)", "graphics_mandelbrot(120, 90)"),
    ("text_regex(20000)", "text_regex(20000)"),
]
