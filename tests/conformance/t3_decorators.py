# Tier 3: function decorators, decorator factories, stacking, class decorators.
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


# Simple decorator.
def trace(fn):
    def wrapper(*args, **kwargs):
        return "[" + fn(*args, **kwargs) + "]"
    wrapper.__name__ = fn.__name__
    return wrapper


@trace
def hello(name):
    return "hi " + name


check("simple_decorator", hello("bob"), "[hi bob]")
check("decorator_wrapped_name", hello.__name__, "hello")
check("decorator_replaced_function", hello is not None, True)


# Decorator preserving metadata manually.
def tag(label):
    def deco(fn):
        def wrapper(*args, **kwargs):
            result = fn(*args, **kwargs)
            return (label, result)
        wrapper.__name__ = fn.__name__
        wrapper.__doc__ = fn.__doc__
        wrapper.label = label
        return wrapper
    return deco


@tag("math")
def add(a, b):
    """Add two values."""
    return a + b


check("decorator_factory_call", add(2, 3), ("math", 5))
check("decorator_factory_name", add.__name__, "add")
check("decorator_factory_doc", add.__doc__, "Add two values.")
check("decorator_factory_attr", add.label, "math")


# Stacked decorators: application order is bottom-up.
order = []


def first(fn):
    def wrapper(*args):
        order.append("first-before")
        result = fn(*args)
        order.append("first-after")
        return "F(" + result + ")"
    return wrapper


def second(fn):
    def wrapper(*args):
        order.append("second-before")
        result = fn(*args)
        order.append("second-after")
        return "S(" + result + ")"
    return wrapper


@first
@second
def leaf(value):
    order.append("leaf")
    return value


check("stacked_result", leaf("x"), "F(S(x))")
check("stacked_order", order,
      ["first-before", "second-before", "leaf", "second-after", "first-after"])
order.clear()

# Decorator registration side effect runs at definition time.
registry = []


def register(fn):
    registry.append(fn.__name__)
    return fn


@register
def alpha():
    return "alpha"


@register
def beta():
    return "beta"


check("register_at_definition", registry, ["alpha", "beta"])
check("registered_call", alpha() + beta(), "alphabeta")


# Decorator with arguments applied to multiple functions.
def repeat(times):
    def deco(fn):
        def wrapper(*args):
            return [fn(*args) for _ in range(times)]
        return wrapper
    return deco


@repeat(3)
def ping(x):
    return "pong" + str(x)


check("repeat_decorator", ping(1), ["pong1", "pong1", "pong1"])


# Decorator on method: self is passed through *args.
def logged_method(fn):
    def wrapper(self, *args, **kwargs):
        self.calls.append(fn.__name__)
        return fn(self, *args, **kwargs)
    return wrapper


class Service:
    def __init__(self):
        self.calls = []

    @logged_method
    def fetch(self, key):
        return "value:" + key

    @logged_method
    def store(self, key, value):
        return (key, value)


svc = Service()
check("decorated_method_fetch", svc.fetch("a"), "value:a")
check("decorated_method_store", svc.store("b", 2), ("b", 2))
check("decorated_method_calls", svc.calls, ["fetch", "store"])
svc2 = Service()
check("decorated_method_per_instance", svc2.calls, [])
check("decorated_method_own_state", svc2.fetch("c"), "value:c")

# Decorator with classmethod/staticmethod ordering.
class Factory:
    prefix = "P:"

    @classmethod
    @logged_method
    def make(cls, x):
        return cls.prefix + str(x)


# logged_method expects instance with .calls, so use a simpler classmethod decorator.
def upper_result(fn):
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs).upper()
    return wrapper


class UpperFactory:
    prefix = "p:"

    @classmethod
    @upper_result
    def make(cls, x):
        return cls.prefix + str(x)

    @staticmethod
    @upper_result
    def static_make(x):
        return "s:" + str(x)


check("decorator_under_classmethod", UpperFactory.make(3), "P:3")
check("decorator_under_staticmethod", UpperFactory.static_make(4), "S:4")

# Class decorator: mutate class and return same class or replacement.
def add_repr(cls):
    def __repr__(self):
        return "%s(%s)" % (cls.__name__, self.value)
    cls.__repr__ = __repr__
    cls.decorated = True
    return cls


@add_repr
class Box:
    def __init__(self, value):
        self.value = value


check("class_decorator_repr", repr(Box(7)), "Box(7)")
check("class_decorator_attr", Box.decorated, True)
check("class_decorator_call", Box(1).value, 1)


def with_version(version):
    def deco(cls):
        cls.version = version
        return cls
    return deco


@with_version("2.0")
class Plugin:
    pass


check("class_decorator_with_args", Plugin.version, "2.0")


# Class decorator replacing class.
def seal(cls):
    class Sealed(cls):
        sealed = True
    Sealed.__name__ = cls.__name__
    return Sealed


@seal
class Open:
    def greet(self):
        return "hello"


check("class_decorator_replacement", type(Open()).__name__, "Open")
check("class_decorator_replacement_attr", Open().sealed, True)
check("class_decorator_replacement_method", Open().greet(), "hello")


# Decorator with exception handling.
def fallback(default):
    def deco(fn):
        def wrapper(*args):
            try:
                return fn(*args)
            except ZeroDivisionError:
                return default
            except ValueError as exc:
                return "value-error:" + str(exc)
        return wrapper
    return deco


@fallback(-1)
def safe_div(a, b):
    return a / b


@fallback("bad")
def parse_int(s):
    return int(s)


check("fallback_ok", safe_div(10, 4), 2.5)
check("fallback_zero", safe_div(1, 0), -1)
check("fallback_value_error", parse_int("abc"), "value-error:invalid literal for int() with base 10: 'abc'")
check("fallback_ok_int", parse_int("12"), 12)

# Decorator stacking with arguments and methods.
def prefix(p):
    def deco(fn):
        def wrapper(*args):
            return p + fn(*args)
        return wrapper
    return deco


def suffix(s):
    def deco(fn):
        def wrapper(*args):
            return fn(*args) + s
        return wrapper
    return deco


@prefix("<")
@suffix(">")
def word():
    return "mid"


check("stacked_with_args", word(), "<mid>")

# Decorator applied to lambda via direct call.
wrapped_lambda = trace(lambda name: "yo " + name)
check("decorate_lambda", wrapped_lambda("ann"), "[yo ann]")

# __wrapped__ style manual reference.
def keep_ref(fn):
    def wrapper(*args):
        return fn(*args)
    wrapper.original = fn
    return wrapper


@keep_ref
def original_fn(x):
    return x + 1


check("decorator_original_ref", original_fn(4), 5)
check("decorator_original_call", original_fn.original(4), 5)

# Decorated recursive function: wrapper is visible inside via global name.
def memo_simple(fn):
    cache = {}

    def wrapper(n):
        if n not in cache:
            cache[n] = fn(n)
        return cache[n]
    wrapper.cache = cache
    return wrapper


@memo_simple
def slow_square(n):
    return n * n


check("memo_square", slow_square(5), 25)
check("memo_cache_populated", slow_square.cache, {5: 25})
check("memo_other", slow_square(6), 36)
check("memo_cache_two", sorted(slow_square.cache.items()), [(5, 25), (6, 36)])
print("SUMMARY passed=%d failed=%d" % (passed, failed))
