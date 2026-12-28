# Tier 3: generators, yield, send, throw, close, yield from and generator expressions.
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


# Basic generator function.
def count_down(n):
    while n > 0:
        yield n
        n -= 1


g = count_down(3)
check("generator_type", type(g).__name__, "generator")
check("next_1", next(g), 3)
check("next_2", next(g), 2)
check("list_rest", list(g), [1])
check("exhausted", list(g), [])
try:
    next(g)
except StopIteration:
    check("stop_iteration", "StopIteration", "StopIteration")
check("next_default", next(g, "end"), "end")

check("list_generator", list(count_down(4)), [4, 3, 2, 1])
check("sum_generator", sum(count_down(5)), 15)
check("for_generator", [x * 2 for x in count_down(3)], [6, 4, 2])
check("max_generator", max(count_down(4)), 4)
check("generator_in_zip", list(zip(count_down(3), "abc")), [(3, "a"), (2, "b"), (1, "c")])

# Function with yield returns generator without executing body until iterated.
started = []


def lazy_gen():
    started.append("start")
    yield 1
    started.append("middle")
    yield 2
    started.append("end")


lg = lazy_gen()
check("lazy_not_started", started, [])
check("lazy_first_next", next(lg), 1)
check("lazy_started_one", started, ["start"])
check("lazy_list_rest", list(lg), [2])
check("lazy_all_started", started, ["start", "middle", "end"])

# Yield with multiple values per iteration.
def pairs(n):
    for i in range(n):
        yield i, i * i


check("yield_tuple", list(pairs(3)), [(0, 0), (1, 1), (2, 4)])
for a, b in pairs(2):
    check("unpack_yield_%d" % a, b, a * a)

# Return value carried in StopIteration.value.
def with_return():
    yield 1
    return "finished"


wr = with_return()
check("return_gen_first", next(wr), 1)
try:
    next(wr)
except StopIteration as exc:
    check("return_gen_value", exc.value, "finished")

# Empty generator.
def empty_gen():
    if False:
        yield 1


check("empty_generator", list(empty_gen()), [])


# Generator that returns before yielding anything.
def immediate_return():
    return 5
    yield 1


check("immediate_return_gen_type", type(immediate_return()).__name__, "generator")
check("immediate_return_list", list(immediate_return()), [])

# send() into generator.
def accumulator():
    total = 0
    while True:
        value = yield total
        if value is None:
            value = 0
        total += value


acc = accumulator()
check("acc_prime", next(acc), 0)
check("acc_send_5", acc.send(5), 5)
check("acc_send_3", acc.send(3), 8)
check("acc_send_10", acc.send(10), 18)
check("acc_send_none", acc.send(None), 18)
acc.close()

try:
    acc.send(1)
except StopIteration:
    check("send_after_close", "StopIteration", "StopIteration")


# Generator using sent value to compute.
def echo_upper():
    received = []
    while True:
        item = yield ("got", len(received))
        if item is None:
            break
        received.append(item)
    return received


eu = echo_upper()
check("echo_prime", next(eu), ("got", 0))
check("echo_send_a", eu.send("a"), ("got", 1))
check("echo_send_b", eu.send("b"), ("got", 2))
try:
    eu.send(None)
except StopIteration as exc:
    check("echo_return", exc.value, ["a", "b"])


# throw() into generator.
def catcher():
    try:
        value = yield "ready"
        yield "after:" + str(value)
    except ValueError as exc:
        yield "caught:" + str(exc)


tc = catcher()
check("throw_prime", next(tc), "ready")
check("throw_result", tc.throw(ValueError("bad")), "caught:bad")
try:
    next(tc)
except StopIteration:
    check("throw_then_stop", "StopIteration", "StopIteration")


# throw with exception not caught propagates.
def unguarded():
    yield 1
    yield 2


ug = unguarded()
check("unguarded_first", next(ug), 1)
try:
    ug.throw(KeyError("k"))
except KeyError:
    check("unguarded_throw_propagates", "KeyError", "KeyError")
check("unguarded_closed_after_throw", list(ug), [])


# close() runs finally block in generator.
closed_log = []


def resourced():
    try:
        yield "open"
        yield "still-open"
    finally:
        closed_log.append("closed")


rd = resourced()
check("resourced_first", next(rd), "open")
rd.close()
check("close_ran_finally", closed_log, ["closed"])
check("close_exhausts", list(rd), [])


def swallow_close():
    try:
        yield 1
    except GeneratorExit:
        closed_log.append("exit-seen")
        return


sc = swallow_close()
next(sc)
sc.close()
check("close_generatorexit", closed_log[-1], "exit-seen")


# yield from delegation.
def inner():
    yield "a"
    yield "b"
    return "inner-result"


def outer():
    result = yield from inner()
    yield "outer:" + result


check("yield_from_list", list(outer()), ["a", "b", "outer:inner-result"])
check("yield_from_nested", list(outer()), ["a", "b", "outer:inner-result"])


def chain(*iterables):
    for it in iterables:
        yield from it


check("yield_from_chain", list(chain([1, 2], "ab", (True,))), [1, 2, "a", "b", True])
check("yield_from_str", list(chain("xyz")), ["x", "y", "z"])


def flatten(nested):
    for item in nested:
        if isinstance(item, list):
            yield from flatten(item)
        else:
            yield item


check("flatten_recursive", list(flatten([1, [2, [3, 4]], 5, [[6]]])), [1, 2, 3, 4, 5, 6])

# Generator expressions.
gexp = (x * x for x in range(5))
check("genexp_type", type(gexp).__name__, "generator")
check("genexp_list", list(gexp), [0, 1, 4, 9, 16])
check("genexp_sum", sum(x for x in range(1, 5)), 10)
check("genexp_filter", list(x for x in range(10) if x % 3 == 0), [0, 3, 6, 9])
check("genexp_nested", list((x, y) for x in range(2) for y in "ab"),
      [(0, "a"), (0, "b"), (1, "a"), (1, "b")])
check("genexp_any", any(x > 3 for x in [1, 2, 5]), True)
check("genexp_all", all(x > 0 for x in [1, 2, 5]), True)
check("genexp_str_join", ",".join(str(n) for n in range(4)), "0,1,2,3")
check("genexp_consumed_once", (lambda ge: (sum(ge), list(ge)))((x for x in [1, 2, 3])), (6, []))
check("genexp_min", min(x * x for x in [-3, 2, -1]), 1)

# Generator expressions are lazy.
lazy_log = []


def lazy_key(x):
    lazy_log.append(x)
    return x


lazy_ge = (lazy_key(x) for x in [1, 2, 3])
check("genexp_lazy_before", lazy_log, [])
check("genexp_lazy_next", next(lazy_ge), 1)
check("genexp_lazy_after_one", lazy_log, [1])
check("genexp_lazy_rest", list(lazy_ge), [2, 3])
check("genexp_lazy_all", lazy_log, [1, 2, 3])

# Generator with nested loop and early return.
def take(it, n):
    result = []
    for item in it:
        if len(result) >= n:
            break
        result.append(item)
    return result


def naturals():
    n = 0
    while True:
        yield n
        n += 1


check("take_from_infinite", take(naturals(), 5), [0, 1, 2, 3, 4])

# Generators are single-use iterators.
single = (x for x in [1, 2])
first_pass = list(single)
second_pass = list(single)
check("single_use", (first_pass, second_pass), ([1, 2], []))

# Generator inside class method.
class Fib:
    def __init__(self, count):
        self.count = count

    def generate(self):
        a, b = 0, 1
        for _ in range(self.count):
            yield a
            a, b = b, a + b


check("method_generator", list(Fib(8).generate()), [0, 1, 1, 2, 3, 5, 8, 13])

# yield from with generator expression argument.
def wrap(gen):
    yield from gen
    yield "done"


check("yield_from_genexp", list(wrap(x * 10 for x in range(3))), [0, 10, 20, "done"])
print("SUMMARY passed=%d failed=%d" % (passed, failed))
