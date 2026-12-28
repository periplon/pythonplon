# Tier 2: nested closures, late binding, default-argument capture, scope rules.
passed = 0
failed = 0


def check(label, got, want):
    global passed, failed
    if got == want:
        passed += 1
        print("PASS", label, repr(got))
    else:
        failed += 1
        print("FAIL", label, repr(got), "!=", want)


# Classic late-binding loop.
funcs = [lambda: i for i in range(4)]
check("late_binding_all_last", [f() for f in funcs], [3, 3, 3, 3])

captured = [lambda i=i: i for i in range(4)]
check("default_arg_capture", [f() for f in captured], [0, 1, 2, 3])

def make_mul(n):
    return lambda x: x * n


muls = [make_mul(n) for n in range(1, 5)]
check("factory_capture", [f(10) for f in muls], [10, 20, 30, 40])

# Shared cell between closures.
def make_pair():
    value = 0

    def get():
        return value

    def set_value(new_value):
        nonlocal value
        value = new_value

    def inc():
        nonlocal value
        value += 1

    return get, set_value, inc


get_v, set_v, inc_v = make_pair()
set_v(10)
check("shared_cell_set", get_v(), 10)
inc_v()
inc_v()
check("shared_cell_inc", get_v(), 12)

get2, set2, inc2 = make_pair()
inc2()
check("independent_closures", (get_v(), get2()), (12, 1))

# Closure over mutable container needs no nonlocal.
def make_logger():
    entries = []

    def log(msg):
        entries.append(msg)
        return len(entries)

    return log, entries


log, entries = make_logger()
check("mutable_log_first", log("a"), 1)
check("mutable_log_second", log("b"), 2)
check("mutable_log_entries", entries, ["a", "b"])

# Closure reads variable at call time, after rebinding in enclosing scope.
def outer_rebind():
    x = 1

    def inner():
        return x

    x = 2
    return inner


check("read_at_call_time", outer_rebind()(), 2)

# Nested depth 3.
def depth3(a):
    def level2(b):
        def level3(c):
            return a + b + c
        return level3
    return level2


check("depth3_call", depth3(1)(2)(3), 6)
check("depth3_partial", depth3(10)(20)(0), 30)

# Recursive nested function.
def outer_fact():
    def fact(n):
        if n <= 1:
            return 1
        return n * fact(n - 1)
    return fact


check("nested_recursion", outer_fact()(6), 720)

# Inner function does not leak to enclosing scope.
def no_leak_scope():
    def only_inner():
        return 42
    return only_inner()


check("inner_callable_in_scope", no_leak_scope(), 42)
try:
    only_inner
    check("inner_not_visible_outside", "visible", "hidden")
except NameError:
    check("inner_not_visible_outside", "hidden", "hidden")

# Local assignment makes variable local throughout the function.
local_x = "global"


def local_shadow():
    local_x = "local"
    return local_x


check("shadow_returns_local", local_shadow(), "local")
check("shadow_global_intact", local_x, "global")


def read_before_assign():
    try:
        y = y + 1
        return "no error"
    except UnboundLocalError:
        return "UnboundLocalError"
    finally:
        y = 1


check("unbound_local_error", read_before_assign(), "UnboundLocalError")


def assign_after_read_error():
    if False:
        z = 1
    try:
        return z
    except UnboundLocalError:
        return "unbound"


check("unbound_local_even_in_dead_branch", assign_after_read_error(), "unbound")

# global declared inside nested function.
global_holder = 0


def change_global_from_nested():
    def inner():
        global global_holder
        global_holder += 5
    inner()
    return global_holder


check("nested_global", change_global_from_nested(), 5)
check("nested_global_persisted", global_holder, 5)

# nonlocal requires binding in enclosing function scope.
def nonlocal_aug():
    count = 10

    def bump():
        nonlocal count
        count *= 2
        return count

    return bump(), count, bump()


check("nonlocal_aug_values", nonlocal_aug(), (20, 20, 40))

# Closure with default parameters combined with nonlocal-free state.
def counter_factory(start=0):
    def step(amount=1):
        nonlocal start
        start += amount
        return start
    return step


step1 = counter_factory(100)
check("counter_factory_1", step1(), 101)
check("counter_factory_2", step1(9), 110)
step2 = counter_factory()
check("counter_factory_default", step2(), 1)

# Comprehension variable scoping in Python 3.
outer_i = "kept"
data = [outer_i for outer_i in range(3)]
check("comprehension_result", data, [0, 1, 2])
check("comprehension_no_leak", outer_i, "kept")

# Lambda late binding on mutated nonlocal.
def make_toggle():
    state = ["off"]

    def toggle():
        state[0] = "on" if state[0] == "off" else "off"
        return state[0]

    return toggle


toggle = make_toggle()
check("toggle_1", toggle(), "on")
check("toggle_2", toggle(), "off")
check("toggle_3", toggle(), "on")

# Function attributes are separate from local scope.
def with_attr():
    return 1


with_attr.marker = "yes"
check("func_attr_set", with_attr.marker, "yes")
check("func_attr_does_not_affect_call", with_attr(), 1)
check("func_name", with_attr.__name__, "with_attr")

# Closures capturing loop variable via helper call (fix pattern).
def bind(v):
    return lambda: v


bound = [bind(i) for i in range(3)]
check("bind_pattern", [f() for f in bound], [0, 1, 2])

# Scope of parameters and defaults.
def defaults_are_evaluated_once(acc=[]):
    acc.append(1)
    return len(acc)


check("mutable_default_first", defaults_are_evaluated_once(), 1)
check("mutable_default_second", defaults_are_evaluated_once(), 2)
check("mutable_default_third", defaults_are_evaluated_once(), 3)


def fresh_default(acc=None):
    if acc is None:
        acc = []
    acc.append(1)
    return len(acc)


check("none_default_first", fresh_default(), 1)
check("none_default_second", fresh_default(), 1)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
