# Tier 1: functions, arguments, defaults, keyword args, *args/**kwargs, recursion, closures.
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


def add(a, b):
    return a + b


def greet(name):
    """Return a greeting."""
    return "Hello, " + name


def no_return():
    x = 1


def square(n):
    return n * n


check("basic_call", add(2, 3), 5)
check("negative_args", add(-5, 8), 3)
check("string_args", add("ab", "cd"), "abcd")
check("docstring", greet.__doc__, "Return a greeting.")
check("greet_call", greet("Python"), "Hello, Python")
check("no_return_is_none", no_return(), None)
check("call_expr", square(add(1, 2)), 9)


def power(base, exp=2):
    result = 1
    for _ in range(exp):
        result *= base
    return result


check("default_used", power(5), 25)
check("default_overridden", power(2, 8), 256)
check("default_expression", power(3, exp=3), 27)


def describe(a, b=2, c=3):
    return (a, b, c)


check("defaults_positional", describe(1), (1, 2, 3))
check("defaults_partial", describe(1, 20), (1, 20, 3))
check("defaults_all", describe(1, 20, 30), (1, 20, 30))
check("keyword_skip", describe(1, c=30), (1, 2, 30))
check("keyword_out_of_order", describe(c=30, a=10, b=20), (10, 20, 30))


def collect(*args):
    return args


check("varargs_empty", collect(), ())
check("varargs_three", collect(1, 2, 3), (1, 2, 3))
check("varargs_mixed", collect("a", 2, [3]), ("a", 2, [3]))


def kw(**kwargs):
    return sorted(kwargs.items())


check("kwargs_empty", kw(), [])
check("kwargs_two", kw(x=1, y="two"), [("x", 1), ("y", "two")])


def mixed(a, b=2, *args, **kwargs):
    return (a, b, args, sorted(kwargs.items()))


check("mixed_only_a", mixed(1), (1, 2, (), []))
check("mixed_all", mixed(1, 5, 6, 7, z=9, y=8), (1, 5, (6, 7), [("y", 8), ("z", 9)]))


def only_kw(*, key, default=0):
    return key, default


check("keyword_only", only_kw(key=5), (5, 0))
check("keyword_only_default", only_kw(key=5, default=6), (5, 6))


def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)


def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


def gcd(a, b):
    if b == 0:
        return a
    return gcd(b, a % b)


check("factorial_0", factorial(0), 1)
check("factorial_5", factorial(5), 120)
check("factorial_20", factorial(20), 2432902008176640000)
check("fib_10", fib(10), 55)
check("fib_15", fib(15), 610)
check("recursive_gcd", gcd(48, 18), 6)
check("mutual_recursion_check", fib(7) + factorial(4), 37)


def outer(x):
    def inner(y):
        return x + y
    return inner


add5 = outer(5)
check("closure_basic", add5(10), 15)
check("closure_second_instance", outer(100)(1), 101)
check("closure_independent", add5(1), 6)


def make_counter():
    count = 0

    def inc():
        nonlocal count
        count += 1
        return count

    return inc, lambda: count


inc, get = make_counter()
check("nonlocal_first", inc(), 1)
check("nonlocal_second", inc(), 2)
check("nonlocal_observed", get(), 2)

counter2, get2 = make_counter()
check("nonlocal_fresh_closure", counter2(), 1)
check("nonlocal_other_unaffected", get(), 2)


def apply_twice(fn, value):
    return fn(fn(value))


check("higher_order", apply_twice(lambda x: x * 3, 2), 18)


def swap_keyword(a, b):
    return b, a


check("function_calls_in_expr", add(square(3), square(4)), 25)
check("keyword_reordered_call", swap_keyword(b=2, a=1), (2, 1))


def returns_func(choice):
    if choice:
        return lambda x: x + 1
    return lambda x: x - 1


check("return_lambda_true", returns_func(True)(10), 11)
check("return_lambda_false", returns_func(False)(10), 9)


def multi_return(kind, a, b):
    if kind == "sum":
        return a + b
    if kind == "prod":
        return a * b
    return None


check("multi_return_sum", multi_return("sum", 3, 4), 7)
check("multi_return_prod", multi_return("prod", 3, 4), 12)
check("multi_return_none", multi_return("other", 3, 4), None)
check("function_type", type(add).__name__, "function")
check("callable_function", callable(add), True)
check("callable_lambda", callable(lambda: 1), True)
check("callable_int", callable(5), False)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
