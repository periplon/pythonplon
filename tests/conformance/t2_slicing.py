# Tier 2: slicing semantics, negative steps, slice assignment/deletion, slice objects.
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


S = "abcdefgh"
L = [0, 1, 2, 3, 4, 5, 6, 7]
T = tuple(range(8))
R = range(8)

# Basic slicing across sequence types.
check("str_slice", S[2:5], "cde")
check("list_slice", L[2:5], [2, 3, 4])
check("tuple_slice", T[2:5], (2, 3, 4))
check("range_slice", list(R[2:5]), [2, 3, 4])
check("range_slice_type", type(R[2:5]).__name__, "range")
check("range_step_slice", list(R[1:7:2]), [1, 3, 5])
check("str_neg_indices", S[-3:-1], "fg")
check("list_neg_indices", L[-3:-1], [5, 6])
check("str_neg_start", S[-3:], "fgh")
check("list_neg_end", L[:-3], [0, 1, 2, 3, 4])

# Out-of-bounds slices clamp.
check("str_clamp_end", S[5:100], "fgh")
check("list_clamp_start", L[-100:2], [0, 1])
check("list_fully_out", L[100:200], [])
check("str_reverse_limits", S[100:-100], "")
check("list_empty_bounds", L[4:4], [])

# Step slicing.
check("str_step_2", S[::2], "aceg")
check("str_step_3", S[1::3], "beh")
check("list_step_3", L[::3], [0, 3, 6])
check("tuple_step_neg", T[::-2], (7, 5, 3, 1))
check("range_step_2", list(R[::2]), [0, 2, 4, 6])
check("str_reverse", S[::-1], "hgfedcba")
check("list_reverse", L[::-1], [7, 6, 5, 4, 3, 2, 1, 0])
check("str_reverse_partial", S[5:1:-1], "fedc")
check("list_reverse_partial", L[6:2:-2], [6, 4])
check("str_neg_step_clamp", S[100:0:-1], "hgfedcb")
check("list_neg_step_neg_bounds", L[-1:-5:-1], [7, 6, 5, 4])
check("tuple_reverse_step_1", T[::-1][:3], (7, 6, 5))

# Negative step with positive start/stop edge cases.
check("neg_step_start_stop_equal", L[3:3:-1], [])
check("neg_step_start_lt_stop", L[1:4:-1], [])
check("neg_step_zero_stop", L[4::-1], [4, 3, 2, 1, 0])
check("neg_step_zero_stop_neg", L[:-3:-1], [7, 6])
check("neg_step_none_both", L[::2], [0, 2, 4, 6])
check("neg_step_none_both_minus1", L[::-1], [7, 6, 5, 4, 3, 2, 1, 0])

# Zero step is an error.
try:
    _ = L[::0]
except ValueError as exc:
    check("zero_step_list", type(exc).__name__, "ValueError")
    print("INFO zero_step", str(exc))
try:
    _ = S[::0]
except ValueError:
    check("zero_step_str", "ValueError", "ValueError")

# slice() objects.
sl = slice(1, 5, 2)
check("slice_apply_list", L[sl], [1, 3])
check("slice_apply_str", S[sl], "bd")
check("slice_apply_tuple", T[sl], (1, 3))
check("slice_attrs", (sl.start, sl.stop, sl.step), (1, 5, 2))
check("slice_defaults", (slice(3).start, slice(3).stop, slice(3).step), (None, 3, None))
check("slice_indices_len", slice(1, 5, 2).indices(4), (1, 4, 2))
check("slice_indices_neg", slice(None, None, -1).indices(5), (4, -1, -1))
check("slice_indices_clamp", slice(-100, 100, 3).indices(5), (0, 5, 3))
check("slice_eq", slice(1, 2) == slice(1, 2), True)

# Slice copying.
orig = [1, 2, 3]
cp = orig[:]
cp[0] = 99
check("slice_copy_independent", orig, [1, 2, 3])
rev_copy = orig[::-1]
check("slice_reverse_copy", rev_copy, [3, 2, 1])

# Slice assignment.
a = [0, 1, 2, 3, 4]
a[1:3] = ["a", "b"]
check("slice_assign_same_len", a, [0, "a", "b", 3, 4])
a = [0, 1, 2, 3, 4]
a[1:3] = [9]
check("slice_assign_shrink", a, [0, 9, 3, 4])
a = [0, 1, 2, 3, 4]
a[1:3] = [7, 8, 9, 10]
check("slice_assign_grow", a, [0, 7, 8, 9, 10, 3, 4])
a = [0, 1, 2]
a[:0] = [-2, -1]
check("slice_assign_prefix", a, [-2, -1, 0, 1, 2])
a = [0, 1, 2]
a[len(a):] = [3]
check("slice_assign_append", a, [0, 1, 2, 3])
a = [0, 1, 2, 3]
a[2:] = []
check("slice_assign_delete_tail", a, [0, 1])
a = [0, 1, 2, 3]
a[:] = [9]
check("slice_assign_replace_all", a, [9])
a = [0, 1, 2, 3]
a[1:3] = "xy"
check("slice_assign_iterator", a, [0, "x", "y", 3])
a = [0, 1, 2, 3, 4, 5]
a[::2] = ["a", "b", "c"]
check("extended_slice_assign", a, ["a", 1, "b", 3, "c", 5])

# Extended slice assignment length mismatch raises ValueError.
try:
    b = [1, 2, 3, 4]
    b[::2] = [1]
except ValueError as exc:
    check("extended_slice_mismatch", type(exc).__name__, "ValueError")
    print("INFO extended_mismatch", str(exc))

try:
    b = [1, 2, 3, 4]
    b[::2] = [1, 2, 3]
except ValueError:
    check("extended_slice_too_long", "ValueError", "ValueError")

# slice assignment on tuple fails (immutable).
try:
    t = (1, 2, 3)
    t[1:2] = (9,)
except TypeError as exc:
    check("tuple_slice_assign", type(exc).__name__, "TypeError")
    print("INFO tuple_slice_assign", str(exc))

# del slices.
d = [0, 1, 2, 3, 4, 5]
del d[1:3]
check("del_slice", d, [0, 3, 4, 5])
d = [0, 1, 2, 3, 4, 5]
del d[::2]
check("del_extended_slice", d, [1, 3, 5])
d = [0, 1, 2, 3, 4, 5]
del d[:]
check("del_all", d, [])
d = [0, 1, 2, 3, 4, 5]
del d[::-2]
check("del_reverse_step", d, [0, 2, 4])
d = [0, 1, 2]
del d[10:20]
check("del_empty_slice", d, [0, 1, 2])

# Slicing with slice assignment and negative bounds.
e = [0, 1, 2, 3, 4]
e[-1:] = [9, 10]
check("neg_slice_assign", e, [0, 1, 2, 3, 9, 10])
e = [0, 1, 2, 3, 4]
e[-3:-1] = []
check("neg_slice_delete", e, [0, 1, 4])

# Nested list slicing shallow copy semantics.
nested = [[1], [2], [3]]
shallow = nested[:]
shallow[0].append(9)
check("shallow_slice_alias", nested, [[1, 9], [2], [3]])
check("shallow_slice_distinct_outer", shallow is nested, False)

# String slicing never errors on out-of-range indices.
check("str_large_start", S[100:], "")
check("str_neg_big", S[-100:2], "ab")
check("str_empty_slice", S[3:3], "")
check("str_step_large", S[::100], "a")

# Slice with variables and expressions.
start = 2
stop = start + 3
check("slice_expr", L[start:stop], [2, 3, 4])
check("slice_neg_expr", L[-start:], [6, 7])
print("SUMMARY passed=%d failed=%d" % (passed, failed))
