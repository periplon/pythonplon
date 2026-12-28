# Benchmark kernels for pythonplon vs CPython. Run via bench/run_bench.py.

def bench_fib(n):
    def fib(k):
        if k < 2:
            return k
        return fib(k - 1) + fib(k - 2)
    return fib(n)

def bench_sum_loop(n):
    total = 0
    i = 0
    while i < n:
        total += i
        i += 1
    return total

def bench_list(n):
    xs = []
    for i in range(n):
        xs.append(i * 2)
    s = 0
    for x in xs:
        s += x
    return s

def bench_dict(n):
    d = {}
    for i in range(n):
        d[i] = i * 3
    s = 0
    for i in range(n):
        s += d[i]
    return s

def bench_str(n):
    parts = []
    for i in range(n):
        parts.append(str(i))
    return len(",".join(parts))

def bench_class(n):
    class Point:
        def __init__(self, x, y):
            self.x = x
            self.y = y
        def norm2(self):
            return self.x * self.x + self.y * self.y
    total = 0
    for i in range(n):
        p = Point(i, i + 1)
        total += p.norm2()
    return total

def bench_sort(n):
    data = [((i * 7919) % n) for i in range(n)]
    data.sort()
    return data[0] + data[-1]

KERNELS = [
    ("fib(22)", "bench_fib(22)"),
    ("sum_loop(200000)", "bench_sum_loop(200000)"),
    ("list(50000)", "bench_list(50000)"),
    ("dict(20000)", "bench_dict(20000)"),
    ("str(20000)", "bench_str(20000)"),
    ("class(20000)", "bench_class(20000)"),
    ("sort(20000)", "bench_sort(20000)"),
]
