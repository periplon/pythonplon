# Tier 1: list/dict/set comprehensions, generator-like loops, lambda and higher-order calls.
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


check("listcomp_basic", [x * 2 for x in range(5)], [0, 2, 4, 6, 8])
check("listcomp_squares", [x * x for x in [1, 2, 3, 4]], [1, 4, 9, 16])
check("listcomp_filter", [x for x in range(10) if x % 2 == 0], [0, 2, 4, 6, 8])
check("listcomp_filter_odd", [x for x in range(10) if x % 2 == 1], [1, 3, 5, 7, 9])
check("listcomp_condition_expr", [x if x > 0 else -x for x in [-2, 3, -1, 4]], [2, 3, 1, 4])
check("listcomp_strings", [s.upper() for s in ["a", "bb"]], ["A", "BB"])
check("listcomp_len_filter", [s for s in ["a", "bbb", "cc"] if len(s) > 1], ["bbb", "cc"])
check("listcomp_nested_pairs", [(x, y) for x in range(2) for y in range(2)],
      [(0, 0), (0, 1), (1, 0), (1, 1)])
check("listcomp_nested_filter", [(x, y) for x in range(3) for y in range(3) if x < y],
      [(0, 1), (0, 2), (1, 2)])
check("listcomp_from_string", [c for c in "abc"], ["a", "b", "c"])
check("listcomp_nested_list", [[j for j in range(i)] for i in range(4)],
      [[], [0], [0, 1], [0, 1, 2]])
check("listcomp_empty", [x for x in []], [])
check("listcomp_bool_filter", [x for x in [0, 1, "", "a", None, 2] if x], [1, "a", 2])
check("setcomp", sorted({x % 3 for x in range(10)}), [0, 1, 2])
check("setcomp_filter", sorted({x * x for x in range(-3, 4)}), [0, 1, 4, 9])
check("setcomp_len", len({x % 4 for x in range(20)}), 4)
check("dictcomp", {x: x * x for x in range(4)}, {0: 0, 1: 1, 2: 4, 3: 9})
check("dictcomp_filter", {x: x * 2 for x in range(6) if x % 2 == 0}, {0: 0, 2: 4, 4: 8})
check("dictcomp_from_pairs", {k: v for k, v in [("a", 1), ("b", 2)]}, {"a": 1, "b": 2})
check("dictcomp_swap", {v: k for k, v in {"a": 1, "b": 2}.items()}, {1: "a", 2: "b"})
check("dictcomp_order", list({x: x for x in [3, 1, 2]}.keys()), [3, 1, 2])
check("dictcomp_len_from_word", {c: 1 for c in "banana"}, {"b": 1, "a": 1, "n": 1})

# Comprehension scope does not leak loop variable.
x = "outer"
_ = [x for x in range(3)]
check("listcomp_no_leak", x, "outer")

# Comprehensions can use outer variables and function calls.
factor = 10
check("listcomp_outer_var", [factor + n for n in range(3)], [10, 11, 12])
check("listcomp_call", [len(s) for s in ["one", "three"]], [3, 5])

# Lambda basics.
double = lambda x: x * 2
check("lambda_one_arg", double(21), 42)
add = lambda a, b: a + b
check("lambda_two_args", add(3, 4), 7)
check("lambda_default", (lambda a, b=5: a + b)(1), 6)
check("lambda_default_override", (lambda a, b=5: a + b)(1, 10), 11)
check("lambda_varargs", (lambda *args: sum(args))(1, 2, 3), 6)
check("lambda_kwargs", (lambda **kw: sorted(kw.items()))(b=2, a=1), [("a", 1), ("b", 2)])
check("lambda_conditional", (lambda n: "even" if n % 2 == 0 else "odd")(7), "odd")
check("lambda_immediate", (lambda x: x + 1)(41), 42)
check("lambda_in_list", [f(3) for f in [lambda x: x + 1, lambda x: x * 2]], [4, 6])
check("lambda_sorted_key", sorted(["bb", "a", "ccc"], key=lambda s: len(s)), ["a", "bb", "ccc"])
check("lambda_sorted_reverse_key", sorted(["bb", "a", "ccc"], key=lambda s: len(s), reverse=True),
      ["ccc", "bb", "a"])
check("lambda_max_key", max([(1, 9), (2, 5)], key=lambda pair: pair[1]), (1, 9))

# map/filter/zip with lambdas and builtins.
check("map_lambda_add", list(map(lambda a, b: a + b, [1, 2, 3], [10, 20, 30])), [11, 22, 33])
check("filter_lambda_neg", list(filter(lambda x: x < 0, [-2, 3, -1, 0])), [-2, -1])
check("map_abs", list(map(abs, [-1, 2, -3])), [1, 2, 3])
check("filter_isinstance", list(filter(lambda x: isinstance(x, int), [1, "a", 2.5, 3])), [1, 3])
check("any_comprehension_like", any([x > 5 for x in [1, 2, 7]]), True)
check("all_comprehension_like", all([x > 0 for x in [1, 2, 7]]), True)

# Dictionary comprehension used to index.
squares = {n: n * n for n in range(5)}
check("dictcomp_lookup", squares[4], 16)
check("dictcomp_missing", squares.get(9), None)

# Nested comprehension with zip.
pairs = list(zip([1, 2], ["a", "b"]))
check("comprehension_zip", {k: v for k, v in pairs}, {1: "a", 2: "b"})
check("comprehension_over_dict", [k + "!" for k in sorted({"b": 1, "a": 2})], ["a!", "b!"])
print("SUMMARY passed=%d failed=%d" % (passed, failed))
