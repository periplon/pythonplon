# Tier 1: try/except/else/finally, raise, exception classes and inheritance.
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


# Simple try/except.
order = []
try:
    order.append("try")
    raise ValueError("bad value")
except ValueError as exc:
    order.append("except")
    check("caught_type", type(exc).__name__, "ValueError")
    check("caught_str", str(exc), "bad value")
    check("caught_args", exc.args, ("bad value",))
check("order_basic", order, ["try", "except"])

# try/except/else/finally ordering without exception.
order = []
try:
    order.append("try")
except ValueError:
    order.append("except")
else:
    order.append("else")
finally:
    order.append("finally")
check("else_finally_order", order, ["try", "else", "finally"])

# try/except/finally ordering with exception; else skipped.
order = []
try:
    order.append("try")
    raise ValueError("boom")
except ValueError:
    order.append("except")
else:
    order.append("else")
finally:
    order.append("finally")
check("except_finally_order", order, ["try", "except", "finally"])

# Multiple except clauses: first matching wins.
def classify_error(kind):
    try:
        if kind == "value":
            raise ValueError("v")
        if kind == "type":
            raise TypeError("t")
        if kind == "zero":
            raise ZeroDivisionError("z")
        if kind == "key":
            raise KeyError("k")
        if kind == "index":
            raise IndexError("i")
        if kind == "name":
            raise NameError("n")
        if kind == "attr":
            raise AttributeError("a")
        if kind == "overflow":
            raise OverflowError("o")
    except ValueError:
        return "value"
    except TypeError:
        return "type"
    except ZeroDivisionError:
        return "zero"
    except KeyError:
        return "key"
    except IndexError:
        return "index"
    except NameError:
        return "name"
    except AttributeError:
        return "attr"
    except OverflowError:
        return "overflow"
    return "none"


check("catch_value", classify_error("value"), "value")
check("catch_type", classify_error("type"), "type")
check("catch_zero", classify_error("zero"), "zero")
check("catch_key", classify_error("key"), "key")
check("catch_index", classify_error("index"), "index")
check("catch_name", classify_error("name"), "name")
check("catch_attr", classify_error("attr"), "attr")
check("catch_overflow", classify_error("overflow"), "overflow")
check("catch_none", classify_error("other"), "none")

# Tuple of exception types.
def catch_tuple(exc):
    try:
        raise exc
    except (ValueError, TypeError) as e:
        return "multi:" + type(e).__name__
    except Exception as e:
        return "other:" + type(e).__name__


check("tuple_catch_first", catch_tuple(ValueError("x")), "multi:ValueError")
check("tuple_catch_second", catch_tuple(TypeError("x")), "multi:TypeError")
check("tuple_catch_other", catch_tuple(KeyError("x")), "other:KeyError")

# Exception hierarchy.
check("zero_is_exception", issubclass(ZeroDivisionError, Exception), True)
check("zero_is_arithmetic", issubclass(ZeroDivisionError, ArithmeticError), True)
check("key_is_lookup", issubclass(KeyError, LookupError), True)
check("index_is_lookup", issubclass(IndexError, LookupError), True)
check("value_is_exception", issubclass(ValueError, Exception), True)
check("exception_is_base", issubclass(Exception, BaseException), True)
check("value_not_keyerror", issubclass(ValueError, KeyError), False)

try:
    raise IndexError("idx")
except LookupError as exc:
    check("catch_via_base", type(exc).__name__, "IndexError")

# Bare except catches everything; except Exception excludes BaseException subclasses like KeyboardInterrupt.
try:
    raise RuntimeError("rt")
except Exception as exc:
    check("catch_exception", str(exc), "rt")

# Re-raise inside except.
def reraise():
    try:
        try:
            raise KeyError("inner")
        except KeyError:
            raise
    except KeyError as exc:
        return exc.args


check("rereraise", reraise(), ("inner",))

# Raising a new exception from an except block.
def translate():
    try:
        try:
            1 / 0
        except ZeroDivisionError:
            raise ValueError("converted")
    except ValueError as exc:
        return str(exc)


check("raise_new", translate(), "converted")

# Exception with multiple args.
try:
    raise ValueError(1, "two", [3])
except ValueError as exc:
    check("multi_args", exc.args, (1, "two", [3]))
    check("multi_args_str", str(exc), "(1, 'two', [3])")

# Exception with no args.
try:
    raise RuntimeError()
except RuntimeError as exc:
    check("empty_args", exc.args, ())
    check("empty_str", str(exc), "")

# Runtime errors raised naturally.
def capture(fn):
    try:
        fn()
    except Exception as exc:
        return type(exc).__name__, exc.args
    return "no error"


check("zero_div_true", capture(lambda: 1 / 0), ("ZeroDivisionError", ("division by zero",)))
check("zero_div_floor", capture(lambda: 1 // 0), ("ZeroDivisionError", ("integer division or modulo by zero",)))
check("zero_mod", capture(lambda: 1 % 0), ("ZeroDivisionError", ("integer division or modulo by zero",)))
check("index_error_list", capture(lambda: [1, 2][5]), ("IndexError", ("list index out of range",)))
check("index_error_tuple", capture(lambda: (1,)[3]), ("IndexError", ("tuple index out of range",)))
check("key_error", capture(lambda: {}["x"]), ("KeyError", ("x",)))
check("name_error_type", capture(lambda: undefined_name_xyz), ("NameError", ("name 'undefined_name_xyz' is not defined",)))
check("type_error_add", capture(lambda: 1 + "a"), ("TypeError", ("unsupported operand type(s) for +: 'int' and 'str'",)))
check("value_error_int", capture(lambda: int("abc")), ("ValueError", ("invalid literal for int() with base 10: 'abc'",)))
check("attr_error", capture(lambda: (1).__nonexistent_attr__), ("AttributeError", ("'int' object has no attribute '__nonexistent_attr__'",)))

# Custom exception classes.
class AppError(Exception):
    pass


class NotFound(AppError):
    def __init__(self, key):
        super().__init__("missing: " + str(key))
        self.key = key


check("custom_is_exception", issubclass(AppError, Exception), True)
check("custom_child", issubclass(NotFound, AppError), True)

try:
    raise NotFound("user42")
except AppError as exc:
    check("custom_caught_as_base", type(exc).__name__, "NotFound")
    check("custom_message", str(exc), "missing: user42")
    check("custom_attr", exc.key, "user42")

# finally runs even when exception propagates.
events = []


def finally_propagates():
    try:
        try:
            raise ValueError("leak")
        finally:
            events.append("finally")
    except ValueError:
        events.append("outer caught")


finally_propagates()
check("finally_runs_on_propagate", events, ["finally", "outer caught"])

# finally runs on return and can override return value.
def finally_with_return():
    try:
        return "from-try"
    finally:
        events.append("finally-return")


result = finally_with_return()
check("finally_return_value", result, "from-try")
check("finally_return_ran", events[-1], "finally-return")


def finally_overrides():
    try:
        return 1
    finally:
        return 2


check("finally_override_return", finally_overrides(), 2)

# Exception in except block replaces original.
order = []
try:
    try:
        raise ValueError("first")
    except ValueError:
        order.append("handling")
        raise RuntimeError("second")
except RuntimeError as exc:
    order.append(str(exc))
check("raise_in_except", order, ["handling", "second"])

# Nested try/except with inner handling.
nested_events = []
try:
    try:
        raise KeyError("k")
    except KeyError:
        nested_events.append("inner")
    raise IndexError("i")
except IndexError:
    nested_events.append("outer")
finally:
    nested_events.append("done")
check("nested_handler_order", nested_events, ["inner", "outer", "done"])

# Loop with exception continues via flag.
attempts = 0
for value in [0, 0, 4]:
    try:
        if value == 0:
            raise ValueError("zero")
        attempts += value
    except ValueError:
        attempts += 100
check("exception_in_loop", attempts, 204)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
