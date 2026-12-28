# Tier 3: async/await, coroutines, async generators, async for/with and asyncio basics.
passed = 0
failed = 0


def check(label, got, want):
    global passed, failed
    if got == want:
        passed += 1
        print("PASS", label, repr(got))
    else:
        failed += 1
        print("FAIL", label, repr(got), "!=", repr(want))


def drive(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as e:
        return e.value


async def add(a, b):
    return a + b


async def chain():
    x = await add(1, 2)
    y = await add(x, 10)
    return y


c = add(2, 3)
check("coro_type", type(c).__name__, "coroutine")
check("coro_send", drive(c), 5)
check("await_chain", drive(chain()), 13)


async def failer():
    raise ValueError("boom")


try:
    drive(failer())
    check("coro_exc", "none", "ValueError")
except ValueError as exc:
    check("coro_exc", str(exc), "boom")


async def agen():
    yield 1
    got = yield 2
    yield got + 10


async def use_agen():
    g = agen()
    check("agen_type", type(g).__name__, "async_generator")
    a = await g.asend(None)
    b = await g.__anext__()
    c = await g.asend(5)
    try:
        await g.__anext__()
        check("agen_stop", "no stop", "StopAsyncIteration")
    except StopAsyncIteration:
        check("agen_stop", "StopAsyncIteration", "StopAsyncIteration")
    await g.aclose()
    return (a, b, c)


check("agen_manual", drive(use_agen()), (1, 2, 15))


async def numbers():
    for i in range(3):
        yield i * 2


async def consume():
    out = []
    async for x in numbers():
        out.append(x)
    return out


check("async_for", drive(consume()), [0, 2, 4])


class AIter:
    def __init__(self):
        self.i = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self.i >= 3:
            raise StopAsyncIteration
        self.i += 1
        return self.i


async def comps():
    xs = [x * 10 async for x in AIter()]
    ys = {x: x + 1 async for x in AIter() if x > 1}
    return xs, ys


check("async_comps", drive(comps()), ([10, 20, 30], {2: 3, 3: 4}))


class AC:
    async def __aenter__(self):
        return "entered"

    async def __aexit__(self, typ, val, tb):
        return typ is not None


async def use_ac():
    log = []
    async with AC() as v:
        log.append(v)
    async with AC():
        log.append("before")
        raise KeyError("x")
    log.append("after")
    return log


check("async_with", drive(use_ac()), ["entered", "before", "after"])


class Awaitable:
    def __await__(self):
        yield 7
        return 42


async def use_awaitable():
    return await Awaitable()


check("custom_awaitable", drive(use_awaitable()), 42)


async def method_holder():
    class C:
        def __init__(self):
            self.base = 10

        async def method(self, x):
            return self.base + x

    return await C().method(5)


check("async_method", drive(method_holder()), 15)

import asyncio


async def work(x):
    await asyncio.sleep(0.01)
    return x * 2


async def main():
    a = await work(2)
    b = await work(3)
    c = await asyncio.gather(work(4), work(5))
    return (a, b, c)


check("asyncio_run", asyncio.run(main()), (4, 6, [8, 10]))
check("is_coro_func", asyncio.iscoroutinefunction(work), True)
cobj = work(1)
check("is_coro_obj", asyncio.iscoroutine(cobj), True)
cobj.close()

# Compile-time syntax validation.
for label, bad in [
    ("bad_await", "def f():\n    await x"),
    ("bad_yieldfrom", "async def f():\n    yield from []"),
    ("bad_return", "async def f():\n    yield 1\n    return 2"),
]:
    try:
        compile(bad, "x", "exec")
        check(label, "no error", "SyntaxError")
    except SyntaxError:
        check(label, "SyntaxError", "SyntaxError")

# Real cooperative event loop concurrency.
order = []


async def worker(name, delay):
    order.append("start " + name)
    await asyncio.sleep(delay)
    order.append("end " + name)
    return name


async def concurrent_gather():
    return await asyncio.gather(worker("a", 0.15), worker("b", 0.05), worker("c", 0.1))


check("gather_results", asyncio.run(concurrent_gather()), ["a", "b", "c"])
check("gather_order", order, ["start a", "start b", "start c", "end b", "end c", "end a"])


async def concurrent_tasks():
    t1 = asyncio.create_task(worker("x", 0.12))
    t2 = asyncio.create_task(worker("y", 0.04))
    await t2
    mid = (t2.done(), t1.done())
    r = await t1
    return mid, r


order = []
check("create_task", asyncio.run(concurrent_tasks()), ((True, False), "x"))
check("create_task_order", order, ["start x", "start y", "end y", "end x"])


async def event_waiters():
    ev = asyncio.Event()
    seen = []

    async def waiter(n):
        await ev.wait()
        seen.append(n)

    t1 = asyncio.create_task(waiter(1))
    t2 = asyncio.create_task(waiter(2))
    await asyncio.sleep(0.02)
    before = ev.is_set()
    ev.set()
    await asyncio.gather(t1, t2)
    return before, ev.is_set(), seen


check("event", asyncio.run(event_waiters()), (False, True, [1, 2]))


async def lock_order():
    lock = asyncio.Lock()
    events = []

    async def critical(n):
        async with lock:
            events.append("in " + str(n))
            await asyncio.sleep(0.02)
            events.append("out " + str(n))

    await asyncio.gather(critical(1), critical(2))
    return events


check("lock", asyncio.run(lock_order()), ["in 1", "out 1", "in 2", "out 2"])


async def queue_exchange():
    q = asyncio.Queue(maxsize=2)
    out = []

    async def producer():
        for i in range(4):
            await q.put(i)

    async def consumer():
        for _ in range(4):
            out.append(await q.get())
            q.task_done()

    pt = asyncio.create_task(producer())
    ct = asyncio.create_task(consumer())
    await pt
    await q.join()
    await ct
    return out


check("queue", asyncio.run(queue_exchange()), [0, 1, 2, 3])


async def slow_task():
    await asyncio.sleep(1.0)
    return "late"


async def timeout_case():
    try:
        await asyncio.wait_for(slow_task(), 0.05)
        return "no timeout"
    except asyncio.TimeoutError:
        return "timeout"


check("wait_for_timeout", asyncio.run(timeout_case()), "timeout")


async def completion_order():
    tasks = [worker("p", 0.09), worker("q", 0.03), worker("r", 0.06)]
    got = []
    for coro in asyncio.as_completed(tasks):
        got.append(await coro)
    return got


order = []
check("as_completed", asyncio.run(completion_order()), ["q", "r", "p"])
ends = [e for e in order if e.startswith("end")]
check("as_completed_order", ends, ["end q", "end r", "end p"])


async def agen_sleep():
    for i in range(3):
        await asyncio.sleep(0.02)
        yield i


async def async_gen_concurrency():
    out = []
    async for v in agen_sleep():
        out.append(v)
    comps = [v * 2 async for v in agen_sleep()]
    genexpr = (v + 1 async for v in agen_sleep() if v > 0)
    gen_out = []
    async for v in genexpr:
        gen_out.append(v)
    return out, comps, gen_out


check("async_gen_concurrency", asyncio.run(async_gen_concurrency()), ([0, 1, 2], [0, 2, 4], [2, 3]))

import time


async def real_time_check():
    loop = asyncio.get_running_loop()
    t_loop = loop.time()
    t_ext = time.monotonic()
    t_wall = time.time()
    await asyncio.sleep(0.06)
    return (loop.time() - t_loop >= 0.05
            and time.monotonic() - t_ext >= 0.05
            and time.time() - t_wall >= 0.05)


check("real_wall_clock", asyncio.run(real_time_check()), True)
now_epoch = time.time()
check("utc_epoch_seconds", 1700000000.0 < now_epoch < 2100000000.0, True)

print("SUMMARY passed=%d failed=%d" % (passed, failed))
