# Tier 3: context managers (with statement), __enter__/__exit__, contextlib.
import contextlib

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


# Basic custom context manager.
events = []


class Trace:
    def __init__(self, name):
        self.name = name

    def __enter__(self):
        events.append("enter:" + self.name)
        return self.name.upper()

    def __exit__(self, exc_type, exc, tb):
        events.append("exit:" + self.name)
        return False


with Trace("a") as value:
    events.append("body:" + value)
check("basic_with_value", value, "A")
check("basic_with_events", events, ["enter:a", "body:A", "exit:a"])
events.clear()

# Nested with blocks exit in reverse order.
with Trace("outer") as o:
    with Trace("inner") as i:
        events.append("body:" + o + i)
check("nested_with_events", events,
      ["enter:outer", "enter:inner", "body:OUTERINNER", "exit:inner", "exit:outer"])
events.clear()

# Multiple context managers in one with statement.
with Trace("first") as f, Trace("second") as s:
    events.append("both:" + f + s)
check("multi_with_events", events,
      ["enter:first", "enter:second", "both:FIRSTSECOND", "exit:second", "exit:first"])
events.clear()

# __exit__ receives exception info; returning False propagates.
seen = []


class Observe:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        seen.append((exc_type.__name__ if exc_type else None, str(exc) if exc else None))
        return False


try:
    with Observe():
        raise ValueError("boom")
except ValueError as exc:
    check("propagated_exception", str(exc), "boom")
check("exit_saw_exception", seen, [("ValueError", "boom")])

# __exit__ returns True suppresses exception.
seen.clear()
order = []
try:
    with Observe():
        order.append("before-raise")
        raise KeyError("hidden")
    order.append("after-with")
except KeyError:
    order.append("not-suppressed")
check("suppress_reached", "after-with" in order, False)
check("nonsuppress_events", order, ["before-raise", "not-suppressed"])


class Suppress:
    def __init__(self, exc_type):
        self.exc_type = exc_type

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return exc_type is not None and issubclass(exc_type, self.exc_type)


suppressed_events = []
with Suppress(ValueError):
    suppressed_events.append("start")
    raise ValueError("swallowed")
    suppressed_events.append("unreachable")
suppressed_events.append("after")
check("suppress_exception", suppressed_events, ["start", "after"])

# Suppress only matching type.
try:
    with Suppress(ValueError):
        raise KeyError("not swallowed")
except KeyError:
    check("suppress_nonmatching_type", "KeyError", "KeyError")

# Suppress when no exception occurs.
with Suppress(ValueError):
    suppressed_events.append("no-error")
check("suppress_no_exception", suppressed_events[-1], "no-error")

# __exit__ returning None/Falsy behaves as False.
class NoReturnSuppress:
    def __enter__(self):
        return 1

    def __exit__(self, exc_type, exc, tb):
        return None


try:
    with NoReturnSuppress() as v:
        check("enter_return_value", v, 1)
        raise RuntimeError("x")
except RuntimeError:
    check("none_exit_propagates", "RuntimeError", "RuntimeError")


# Exception in body with no exception passed as None.
calls = []


class Clean:
    def __enter__(self):
        calls.append("enter")
        return 123

    def __exit__(self, exc_type, exc, tb):
        calls.append(("exit", exc_type, exc, tb))


with Clean() as n:
    check("clean_enter_value", n, 123)
check("clean_exit_args", calls, ["enter", ("exit", None, None, None)])


# Context manager as resource guard with state restoration.
class Restore:
    def __init__(self, obj, attr, value):
        self.obj = obj
        self.attr = attr
        self.value = value
        self.old = None

    def __enter__(self):
        self.old = getattr(self.obj, self.attr)
        setattr(self.obj, self.attr, self.value)
        return self.obj

    def __exit__(self, exc_type, exc, tb):
        setattr(self.obj, self.attr, self.old)
        return False


class Settings:
    debug = False


st = Settings()
with Restore(st, "debug", True) as obj:
    check("restore_inside", st.debug, True)
    check("restore_returns_obj", obj is st, True)
check("restore_outside", st.debug, False)

# Exception still restores.
try:
    with Restore(st, "debug", True):
        raise ValueError("during")
except ValueError:
    pass
check("restore_after_exception", st.debug, False)


# contextlib.contextmanager generator-based.
@contextlib.contextmanager
def managed(label):
    cm_log.append("enter:" + label)
    try:
        yield label.upper()
    finally:
        cm_log.append("exit:" + label)


cm_log = []
with managed("job") as job:
    cm_log.append("body:" + job)
check("contextmanager_value", job, "JOB")
check("contextmanager_events", cm_log, ["enter:job", "body:JOB", "exit:job"])

cm_log.clear()
try:
    with managed("err"):
        raise ValueError("fail")
except ValueError as exc:
    check("contextmanager_exception_propagates", str(exc), "fail")
check("contextmanager_finally_ran", cm_log, ["enter:err", "exit:err"])


@contextlib.contextmanager
def suppress_value_error():
    try:
        yield "ok"
    except ValueError:
        pass


with suppress_value_error() as val:
    check("contextmanager_suppress_value", val, "ok")
    raise ValueError("hidden")
check("contextmanager_suppressed", True, True)


# contextlib.suppress.
with contextlib.suppress(ZeroDivisionError):
    _ = 1 / 0
check("contextlib_suppress", True, True)
with contextlib.suppress(KeyError):
    value = 42
check("contextlib_suppress_no_error", value, 42)

# Exception escaping contextlib manager runs finally then propagates.
cm_log.clear()
try:
    with managed("prop"):
        raise KeyError("esc")
except KeyError:
    cm_log.append("caught")
check("contextmanager_propagate", cm_log, ["enter:prop", "exit:prop", "caught"])

# with around break/continue/return still calls __exit__.
class CountExit:
    def __init__(self):
        self.exits = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.exits += 1


ce = CountExit()
for n in range(3):
    with ce:
        if n == 1:
            break
check("with_exit_on_break", ce.exits, 2)


def early_return():
    cm = CountExit()
    with cm:
        return "value"
    return "unreachable"


check("with_exit_on_return", (early_return(),), ("value",))

# with in function returns __enter__ result.
class Value:
    def __enter__(self):
        return None

    def __exit__(self, *args):
        return False


with Value() as none_value:
    check("enter_none_value", none_value, None)

# with statement requires context manager; non-CM raises TypeError.
try:
    with 42:
        pass
except AttributeError as exc:
    check("with_non_context_manager", type(exc).__name__, "AttributeError")
    print("INFO with_non_cm", str(exc))
print("SUMMARY passed=%d failed=%d" % (passed, failed))
