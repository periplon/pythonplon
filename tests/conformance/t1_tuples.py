# Tier 1: tuples, packing/unpacking, indexing, slicing and use as dict keys.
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


check("literal", (1, 2, 3), (1, 2, 3))
check("empty", (), ())
check("single_needs_comma", (5,), (5,))
check("single_type", type((5,)), tuple)
check("parenthesized_expr", (1), 1)
check("tuple_from_list", tuple([1, 2, 3]), (1, 2, 3))
check("tuple_from_str", tuple("abc"), ("a", "b", "c"))
check("tuple_from_range", tuple(range(4)), (0, 1, 2, 3))
check("mixed", (1, "a", 3.0, None, True), (1, "a", 3.0, None, True))
check("nested", ((1, 2), (3, (4,))), ((1, 2), (3, (4,))))
check("len", len((1, 2, 3)), 3)
check("len_empty", len(()), 0)
check("index_0", ("a", "b", "c")[0], "a")
check("index_neg", ("a", "b", "c")[-1], "c")
check("slice_basic", (0, 1, 2, 3, 4)[1:4], (1, 2, 3))
check("slice_step", (0, 1, 2, 3, 4)[::2], (0, 2, 4))
check("slice_reverse", (1, 2, 3)[::-1], (3, 2, 1))
check("slice_neg", (1, 2, 3, 4)[-2:], (3, 4))
check("concat", (1, 2) + (3, 4), (1, 2, 3, 4))
check("repeat", (1, 2) * 3, (1, 2, 1, 2, 1, 2))
check("repeat_zero", (1,) * 0, ())
check("in", 2 in (1, 2, 3), True)
check("not_in", 9 in (1, 2, 3), False)
check("eq", (1, 2) == (1, 2), True)
check("neq_list", (1, 2) == [1, 2], False)
check("lt", (1, 2, 3) < (1, 2, 4), True)
check("gt", (2,) > (1, 9, 9), True)
check("count", (1, 2, 1, 3, 1).count(1), 3)
check("index", (10, 20, 30).index(20), 1)

# Unpacking.
a, b, c = (1, 2, 3)
check("unpack_three", (a, b, c), (1, 2, 3))
x, y = [10, 20]
check("unpack_list", (x, y), (10, 20))
p, q = "hi"
check("unpack_string", (p, q), ("h", "i"))
first, *middle, last = (1, 2, 3, 4, 5)
check("starred_unpack_first", first, 1)
check("starred_unpack_middle", middle, [2, 3, 4])
check("starred_unpack_last", last, 5)
head, *tail = [1, 2, 3]
check("starred_head", head, 1)
check("starred_tail", tail, [2, 3])
*init, final = [1, 2, 3]
check("starred_init", init, [1, 2])
check("starred_final", final, 3)

# Swap and nesting.
s1, s2 = 1, 2
s1, s2 = s2, s1
check("swap", (s1, s2), (2, 1))
(a1, b1), c1 = (1, 2), 3
check("nested_unpack", (a1, b1, c1), (1, 2, 3))
for index, value in enumerate(["x", "y"]):
    pass
check("unpack_in_for", (index, value), (1, "y"))

# Tuple as dict keys.
d = {(1, 2): "a", (3, 4): "b"}
check("tuple_key_lookup", d[(1, 2)], "a")
d[(5, 6)] = "c"
check("tuple_key_insert", d[(5, 6)], "c")
check("tuple_key_len", len(d), 3)
check("tuple_key_missing", d.get((9, 9), "none"), "none")

# Tuples are immutable but can contain mutable items.
t = ([1], 2)
t[0].append(3)
check("tuple_with_mutable", t, ([1, 3], 2))
check("tuple_hash_eq", hash((1, 2)) == hash((1, 2)), True)

# Tuple as function return value.
def min_max(values):
    lo = values[0]
    hi = values[0]
    for v in values:
        if v < lo:
            lo = v
        if v > hi:
            hi = v
    return lo, hi


lo, hi = min_max([4, 1, 9, 2])
check("return_tuple_lo", lo, 1)
check("return_tuple_hi", hi, 9)
check("return_tuple_type", type(min_max([1])), tuple)

check("bool_empty", bool(()), False)
check("bool_single", bool((0,)), True)
check("sorted_tuple", sorted((3, 1, 2)), [1, 2, 3])
check("sum_tuple", sum((1, 2, 3)), 6)
check("min_tuple", min((3, 1, 2)), 1)
check("max_tuple", max((3, 1, 2)), 3)
check("list_of_tuples_sort", sorted([(2, "b"), (1, "c"), (2, "a")]),
      [(1, "c"), (2, "a"), (2, "b")])
check("repr_tuple", repr((1, "a", None)), "(1, 'a', None)")
check("repr_single", repr((1,)), "(1,)")
check("tuple_type_name", type(()).__name__, "tuple")
check("tuple_bool", isinstance((), tuple), True)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
