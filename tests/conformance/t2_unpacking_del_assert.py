# Tier 2: advanced unpacking, del variants, augmented assignment targets, walrus operator.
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


# Unpacking with defaults via starred targets and nested shapes.
a, (b, c), *rest = (1, (2, 3), 4, 5, 6)
check("complex_unpack", (a, b, c, rest), (1, 2, 3, [4, 5, 6]))
(x, y), z = "ab", [3]
check("str_and_list_unpack", (x, y, z), ("a", "b", [3]))
first, *mid, last = range(6)
check("range_star_unpack", (first, mid, last), (0, [1, 2, 3, 4], 5))
*p, q, r = "abcd"
check("star_prefix_two", (p, q, r), (["a", "b"], "c", "d"))
try:
    m, n = [], []
except ValueError as exc:
    check("unpack_wrong_count", type(exc).__name__, "ValueError")
    print("INFO unpack_wrong_count", str(exc))

try:
    a1, b1 = (1, 2, 3)
except ValueError as exc:
    check("unpack_too_many", type(exc).__name__, "ValueError")
    print("INFO unpack_too_many", str(exc))

try:
    a2, b2, c2 = (1, 2)
except ValueError as exc:
    check("unpack_too_few", type(exc).__name__, "ValueError")
    print("INFO unpack_too_few", str(exc))

# Starred unpacking in literals.
list_src = [2, 3]
check("list_star_middle", [1, *list_src, 4], [1, 2, 3, 4])
check("list_star_twice", [*[1, 2], *[3]], [1, 2, 3])
check("tuple_star_literal", (*[1], 2), (1, 2))
check("set_star_literal", sorted({*[1, 2], 2, 3}), [1, 2, 3])
check("dict_star_merge", {**{"a": 1, "b": 2}, **{"b": 3, "c": 4}}, {"a": 1, "b": 3, "c": 4})
check("dict_star_order", list({**{"z": 1}, "a": 2, **{"m": 3}}.keys()), ["z", "a", "m"])
check("dict_star_empty", {**{}, "a": 1}, {"a": 1})

# Unpacking in function calls with mixed positional, keyword and starred.
def report(a, b, c=0, *args, **kwargs):
    return (a, b, c, args, sorted(kwargs.items()))


check("call_mixed_1", report(1, 2), (1, 2, 0, (), []))
check("call_mixed_star", report(*[1, 2, 3, 4]), (1, 2, 3, (4,), []))
check("call_mixed_kw", report(1, b=2, c=3, extra=4), (1, 2, 3, (), [("extra", 4)]))
check("call_mixed_all", report(1, *[2], c=3, **{"x": 5, "y": 6}), (1, 2, 3, (), [("x", 5), ("y", 6)]))
check("call_star_generator_expr", max(*([1, 9, 3])), 9)

args = (1, 2)
kwargs = {"c": 3}
check("call_star_vars", report(*args, **kwargs), (1, 2, 3, (), []))

# Duplicate keyword in call raises TypeError.
try:
    report(1, 2, a=3)
except TypeError as exc:
    check("call_duplicate_kw", type(exc).__name__, "TypeError")
    print("INFO duplicate_kw", str(exc))

try:
    report(1, 2, 3, 4, c=5)
except TypeError as exc:
    check("call_got_multiple_values", type(exc).__name__, "TypeError")
    print("INFO multiple_values", str(exc))

# del with multiple targets and subscripts/attributes.
a_del, b_del = 1, 2
del a_del, b_del
try:
    _ = a_del
except NameError:
    check("del_multiple_names", "deleted", "deleted")

lst = [0, 1, 2, 3, 4, 5]
del lst[4], lst[0]
check("del_two_indices", lst, [1, 2, 3, 5])
lst2 = [[1], [2], [3]]
del lst2[1][0]
check("del_nested_subscript", lst2, [[1], [], [3]])
d = {"a": 1, "b": 2, "c": 3}
del d["a"], d["c"]
check("del_two_dict_keys", d, {"b": 2})


class Holder:
    def __init__(self):
        self.x = 1
        self.y = 2


h = Holder()
del h.x, h.y
check("del_two_attrs", (hasattr(h, "x"), hasattr(h, "y")), (False, False))

# Unpacking into del targets? del (a, b) is just del a, b.
p_del, q_del = 10, 20
del (p_del, q_del)
try:
    _ = q_del
except NameError:
    check("del_parenthesized_targets", "deleted", "deleted")

# Augmented assignment to attributes and nested subscripts.
h2 = Holder()
h2.x += 10
h2.x *= 2
check("aug_attr", h2.x, 22)
matrix = [[1, 2], [3, 4]]
matrix[1][0] += 10
check("aug_nested_subscript", matrix, [[1, 2], [13, 4]])
counts = {"a": [0]}
counts["a"][0] += 5
check("aug_dict_list", counts, {"a": [5]})
idx = 0
arr = [10, 20]
arr[idx] += 5
check("aug_computed_index", arr, [15, 20])

# Chained assignment evaluates RHS once.
calls = []


def make_value():
    calls.append(1)
    return [7]


u = v = w = make_value()
check("chained_assign_calls", len(calls), 1)
check("chained_assign_values", (u, v, w), ([7], [7], [7]))
check("chained_assign_alias", u is w, True)
u.append(8)
check("chained_assign_mutation", v, [7, 8])

# Walrus operator (:=).
if (n := 5) > 3:
    check("walrus_if", n, 5)
total = 0
nums = [1, 2, 3, 4]
i = 0
while (value := nums[i] if i < len(nums) else None) is not None:
    total += value
    i += 1
check("walrus_while_total", total, 10)
check("walrus_while_i", i, 4)
check("walrus_in_comprehension", [y for x in [1, 2, 3] if (y := x * 2) > 2], [4, 6])
check("walrus_leaks_to_scope", y, 6)
check("walrus_simple_expr", (z := 10) + 5, 15)
check("walrus_z", z, 10)
check("walrus_in_call_args", report((k := 1), k + 1), (1, 2, 0, (), []))
check("walrus_k", k, 1)

# Tuple/list swap with subscripts.
x1, x2 = [1, 2]
x1, x2 = x2, x1
check("swap_simple", (x1, x2), (2, 1))
arr2 = [1, 2, 3]
arr2[0], arr2[2] = arr2[2], arr2[0]
check("swap_subscripts", arr2, [3, 2, 1])
q = {"a": 1, "b": 2}
q["a"], q["b"] = q["b"], q["a"]
check("swap_dict_values", q, {"a": 2, "b": 1})

# Multiple return values unpacked in various ways.
def stats(values):
    return min(values), max(values), sum(values)


lo, hi, tot = stats([4, 2, 9])
check("unpack_return", (lo, hi, tot), (2, 9, 15))
lo, *mid_stats = stats([1, 5, 3])
check("unpack_return_star", (lo, mid_stats), (1, [5, 9]))

# Unpacking with for target subscripts (assignment targets in loops).
pairs = [[1, 10], [2, 20]]
out = []
for pairs[0][0], pairs[0][1] in pairs:
    out.append((pairs[0][0], pairs[0][1]))
check("for_target_subscript", out, [(1, 10), (2, 20)])
print("SUMMARY passed=%d failed=%d" % (passed, failed))
