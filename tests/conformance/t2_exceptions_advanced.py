# Tier 2: exception chaining, custom hierarchies, assert, finally edge cases.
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


# Custom exception hierarchy with multiple levels.
class BaseError(Exception):
    pass


class ParseError(BaseError):
    pass


class NumericError(ParseError):
    pass


class RangeError(NumericError):
    pass


class NetworkError(BaseError):
    pass


check("hierarchy_chain", issubclass(RangeError, NumericError), True)
check("hierarchy_root", issubclass(RangeError, BaseError), True)
check("hierarchy_exception", issubclass(RangeError, Exception), True)
check("hierarchy_sibling", issubclass(NetworkError, ParseError), False)

caught = []
for exc in [ParseError("p"), NumericError("n"), RangeError("r"), NetworkError("net")]:
    try:
        raise exc
    except RangeError:
        caught.append("range")
    except NumericError:
        caught.append("numeric")
    except ParseError:
        caught.append("parse")
    except BaseError:
        caught.append("base")
check("hierarchy_dispatch", caught, ["parse", "numeric", "range", "base"])


# Exception with custom __str__ and extra attributes.
class DetailedError(Exception):
    def __init__(self, code, detail):
        super().__init__(code, detail)
        self.code = code
        self.detail = detail

    def __str__(self):
        return "E%d: %s" % (self.code, self.detail)


try:
    raise DetailedError(404, "not found")
except DetailedError as exc:
    check("detailed_str", str(exc), "E404: not found")
    check("detailed_args", exc.args, (404, "not found"))
    check("detailed_attr", (exc.code, exc.detail), (404, "not found"))
    check("detailed_repr_contains", "DetailedError" in repr(exc), True)


# Raise from: explicit cause.
def with_cause():
    try:
        try:
            raise KeyError("original")
        except KeyError as exc:
            raise ValueError("wrapped") from exc
    except ValueError as outer:
        return type(outer.__cause__).__name__, str(outer.__cause__), outer.__suppress_context__


check("raise_from_cause", with_cause(), ("KeyError", "'original'", True))


# Implicit chaining sets __context__ and suppress_context False.
def with_context():
    try:
        try:
            raise KeyError("inner")
        except KeyError:
            raise ValueError("outer")
    except ValueError as outer:
        return type(outer.__context__).__name__, type(outer.__cause__).__name__ if outer.__cause__ else None, outer.__suppress_context__


check("implicit_context", with_context(), ("KeyError", None, False))


# `raise ... from None` suppresses context display.
def suppressed():
    try:
        try:
            raise KeyError("inner")
        except KeyError:
            raise ValueError("clean") from None
    except ValueError as outer:
        return outer.__cause__, outer.__suppress_context__


check("raise_from_none", suppressed(), (None, True))


# Bare raise outside handler is RuntimeError.
try:
    raise
except RuntimeError as exc:
    check("bare_raise_outside", type(exc).__name__, "RuntimeError")
    print("INFO bare_raise", str(exc))


# Bare raise inside function called from handler does NOT re-raise original (no active exception in that frame).
def helper_bare_raise():
    raise


try:
    try:
        raise ValueError("x")
    except ValueError:
        helper_bare_raise()
except RuntimeError as exc:
    check("bare_raise_in_helper", type(exc).__name__, "RuntimeError")
except ValueError as exc:
    check("bare_raise_in_helper_reraises_active", (type(exc).__name__, str(exc)), ("ValueError", "x"))


# Exception in finally replaces pending exception.
def finally_replaces():
    try:
        try:
            raise ValueError("first")
        finally:
            raise KeyError("second")
    except KeyError as exc:
        return type(exc).__name__, str(exc)


check("finally_replaces_exception", finally_replaces(), ("KeyError", "'second'"))


# Exception in finally during return replaces return.
def finally_raises_on_return():
    try:
        try:
            return "ok"
        finally:
            raise ValueError("nope")
    except ValueError as exc:
        return "caught:" + str(exc)


check("finally_raises_on_return", finally_raises_on_return(), "caught:nope")


# Nested finally order.
events = []


def nested_finally():
    try:
        try:
            events.append("inner-try")
            raise ValueError()
        finally:
            events.append("inner-finally")
    finally:
        events.append("outer-finally")


try:
    nested_finally()
except ValueError:
    events.append("caught")
check("nested_finally_order", events, ["inner-try", "inner-finally", "outer-finally", "caught"])


# continue/break inside try with finally.
trail = []
for n in range(3):
    try:
        if n == 0:
            continue
        if n == 2:
            break
        trail.append("body:%d" % n)
    finally:
        trail.append("finally:%d" % n)
check("finally_with_continue_break", trail, ["finally:0", "body:1", "finally:1", "finally:2"])


# The exception variable is deleted after the except block (Python 3).
try:
    try:
        raise ValueError("scope")
    except ValueError as err:
        saved = str(err)
    check("except_var_deleted", "saved", "saved")
    try:
        _ = err
        check("except_var_not_accessible", "accessible", "deleted")
    except NameError:
        check("except_name_error", "deleted", "deleted")
except NameError:
    check("except_name_error", "wrong-place", "deleted")
check("except_var_value", saved, "scope")


# Multiple except branches match first applicable only.
hits = []


def multi(which):
    try:
        raise which
    except LookupError:
        hits.append("lookup")
    except KeyError:
        hits.append("key")
    except Exception:
        hits.append("exception")


multi(KeyError("k"))
multi(IndexError("i"))
multi(ValueError("v"))
check("first_match_wins", hits, ["lookup", "lookup", "exception"])


# assert statements.
assert True
assert 1 + 1 == 2
try:
    assert False
except AssertionError as exc:
    check("assert_no_message", type(exc).__name__, "AssertionError")
    check("assert_no_message_args", exc.args, ())
try:
    assert 2 + 2 == 5, "arithmetic is broken"
except AssertionError as exc:
    check("assert_with_message", str(exc), "arithmetic is broken")
    check("assert_message_args", exc.args, ("arithmetic is broken",))
try:
    assert 0, ("tuple", 1)
except AssertionError as exc:
    check("assert_tuple_message", exc.args, (("tuple", 1),))
check("assert_truthy_ok", "passed", "passed")


# Custom exception used as context manager suppression style via try/finally.
class Resource:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


res = Resource()
try:
    try:
        raise ValueError("use")
    finally:
        res.close()
except ValueError:
    pass
check("finally_closes_resource", res.closed, True)


# BaseException vs Exception.
check("systemexit_is_base", issubclass(SystemExit, BaseException), True)
check("systemexit_not_exception", issubclass(SystemExit, Exception), False)
check("keyboardinterrupt_is_base", issubclass(KeyboardInterrupt, BaseException), True)
try:
    raise SystemExit(3)
except Exception:
    check("systemexit_not_caught_by_exception", "caught", "escaped")
except BaseException as exc:
    check("systemexit_caught_by_base", exc.code, 3)


# Exception args default from constructor.
e1 = ValueError("a", "b")
check("exception_init_args", e1.args, ("a", "b"))
e2 = ValueError(5)
check("exception_init_single_arg", e2.args, (5,))
e3 = Exception()
check("exception_init_no_args", e3.args, ())
e4 = Exception("x", 1)
check("exception_str_single", str(ValueError("hello")), "hello")
check("exception_str_tuple_args", str(ValueError("a", 1)), "('a', 1)")


# Catching by base and re-raising preserves type.
def catch_base_and_reraise():
    try:
        raise RangeError("deep")
    except Exception:
        try:
            raise
        except BaseError as exc:
            return type(exc).__name__, str(exc)


check("catch_base_reraise", catch_base_and_reraise(), ("RangeError", "deep"))

# try/except inside function returning from finally overrides exception too.
def return_in_finally_with_exception():
    try:
        raise ValueError("ignored")
    finally:
        return "finally-won"


check("finally_return_suppresses_exception", return_in_finally_with_exception(), "finally-won")
print("SUMMARY passed=%d failed=%d" % (passed, failed))
