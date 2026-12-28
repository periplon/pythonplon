# Tier 1: set literals, membership, deduplication and set operations.
# Set iteration order is never printed; all outputs are sorted.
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


def as_sorted(s):
    return sorted(s)


check("literal", {1, 2, 3}, {1, 2, 3})
check("empty", set(), set())
check("literal_dedup", {1, 2, 2, 3, 1}, {1, 2, 3})
check("literal_len", len({1, 2, 2, 3}), 3)
check("from_list_dedup", as_sorted(set([3, 1, 2, 3, 1])), [1, 2, 3])
check("from_string", as_sorted(set("banana")), ["a", "b", "n"])
check("from_tuple", as_sorted(set((5, 4, 4, 3))), [3, 4, 5])
check("from_range", as_sorted(set(range(3))), [0, 1, 2])
check("empty_len", len(set()), 0)
check("in_true", 2 in {1, 2, 3}, True)
check("in_false", 9 in {1, 2, 3}, False)
check("not_in", 9 not in {1, 2, 3}, True)
check("eq", {1, 2} == {2, 1}, True)
check("eq_list_false", {1, 2} == [1, 2], False)
check("neq", {1, 2} != {1, 3}, True)
check("bool_empty", bool(set()), False)
check("bool_nonempty", bool({0}), True)
check("tuple_member", (1, 2) in {(1, 2), (3, 4)}, True)

s = set()
s.add(1)
s.add(2)
s.add(2)
check("add_dedup", as_sorted(s), [1, 2])
s.add(3)
check("add_third", as_sorted(s), [1, 2, 3])
s.discard(2)
check("discard_present", as_sorted(s), [1, 3])
s.discard(99)
check("discard_missing_no_error", as_sorted(s), [1, 3])
removed = s.remove(1)
check("remove_returns_none", removed, None)
check("remove_result", as_sorted(s), [3])
popped = s.pop()
check("pop_only_element", popped, 3)
check("pop_empties", s, set())

r = {1, 2, 3}
r.remove(2)
check("remove_present", as_sorted(r), [1, 3])
try:
    r.remove(99)
except KeyError as exc:
    check("remove_missing_keyerror", type(exc).__name__, "KeyError")
    check("remove_missing_arg", exc.args, (99,))

a = {1, 2, 3}
b = {2, 3, 4}
check("union", as_sorted(a | b), [1, 2, 3, 4])
check("union_method", as_sorted(a.union(b)), [1, 2, 3, 4])
check("union_multi", as_sorted(a.union({4}, {5})), [1, 2, 3, 4, 5])
check("intersection", as_sorted(a & b), [2, 3])
check("intersection_method", as_sorted(a.intersection(b)), [2, 3])
check("difference", as_sorted(a - b), [1])
check("difference_method", as_sorted(a.difference(b)), [1])
check("difference_direction", as_sorted(b - a), [4])
check("symmetric_difference", as_sorted(a ^ b), [1, 4])
check("symmetric_diff_method", as_sorted(a.symmetric_difference(b)), [1, 4])
check("disjoint_true", {1, 2}.isdisjoint({3, 4}), True)
check("disjoint_false", {1, 2}.isdisjoint({2, 3}), False)
check("issubset_true", {1, 2}.issubset({1, 2, 3}), True)
check("issubset_false", {1, 4}.issubset({1, 2, 3}), False)
check("issuperset_true", {1, 2, 3}.issuperset({1, 2}), True)
check("issuperset_false", {1, 2}.issuperset({1, 2, 3}), False)
check("le_operator", {1, 2} <= {1, 2, 3}, True)
check("lt_operator", {1, 2} < {1, 2, 3}, True)
check("lt_equal_sets", {1, 2} < {1, 2}, False)
check("ge_operator", {1, 2, 3} >= {1, 2}, True)
check("gt_operator", {1, 2, 3} > {1, 2}, True)
check("gt_equal_sets", {1, 2} > {1, 2}, False)
check("union_with_empty", as_sorted({1} | set()), [1])
check("intersection_disjoint", a & {9, 10}, set())
check("difference_empty", as_sorted(a - a), [])

# In-place operators mutate the set.
u = {1, 2}
u |= {2, 3}
check("ior", as_sorted(u), [1, 2, 3])
u &= {2, 3, 4}
check("iand", as_sorted(u), [2, 3])
u -= {3}
check("isub", as_sorted(u), [2])
u ^= {2, 5}
check("ixor", as_sorted(u), [5])

# update / intersection_update / difference_update.
v = {1, 2}
v.update({3, 4}, {4, 5})
check("update_multi", as_sorted(v), [1, 2, 3, 4, 5])
v.intersection_update({2, 4, 5, 6})
check("intersection_update", as_sorted(v), [2, 4, 5])
v.difference_update({5, 6})
check("difference_update", as_sorted(v), [2, 4])
v.symmetric_difference_update({4, 7})
check("symmetric_difference_update", as_sorted(v), [2, 7])

# copy independence.
orig = {1, 2}
dup = orig.copy()
dup.add(3)
check("copy_orig", as_sorted(orig), [1, 2])
check("copy_dup", as_sorted(dup), [1, 2, 3])

# Unique count pattern.
items = ["x", "y", "x", "z", "y", "x"]
check("unique_sorted", as_sorted(set(items)), ["x", "y", "z"])
check("unique_count", len(set(items)), 3)

# frozenset basics.
fs = frozenset([3, 1, 2, 3])
check("frozenset_sorted", as_sorted(fs), [1, 2, 3])
check("frozenset_len", len(fs), 3)
check("frozenset_in", 2 in fs, True)
check("frozenset_union", as_sorted(fs | {4}), [1, 2, 3, 4])
check("frozenset_hashable", {frozenset([1, 2]): "ok"}[frozenset([2, 1])], "ok")
check("set_type", type(set()).__name__, "set")
check("frozenset_type", type(fs).__name__, "frozenset")
print("SUMMARY passed=%d failed=%d" % (passed, failed))
