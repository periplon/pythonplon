# Tier 3: extended set/frozenset semantics, operators, hashing and interactions.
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


def srt(x):
    return sorted(x)


a = {1, 2, 3, 4}
b = {3, 4, 5, 6}
check("set_len", len(a), 4)
check("set_subset_operator", {1, 2} <= a, True)
check("set_proper_subset", {1, 2} < a, True)
check("set_not_proper", a < a, False)
check("set_superset", a >= {1, 2}, True)
check("set_proper_superset", a > {1, 2}, True)
check("set_not_proper_superset", a > a, False)
check("set_union", srt(a | b), [1, 2, 3, 4, 5, 6])
check("set_intersection", srt(a & b), [3, 4])
check("set_difference", srt(a - b), [1, 2])
check("set_symdiff", srt(a ^ b), [1, 2, 5, 6])
check("set_union_multi_method", srt(a.union({10}, {20})), [1, 2, 3, 4, 10, 20])
check("set_intersection_multi", srt(a.intersection({2, 3, 4}, {3, 4, 9})), [3, 4])
check("set_difference_multi", srt(a.difference({1}, {2})), [3, 4])
check("set_symdiff_method", srt(a.symmetric_difference(b)), [1, 2, 5, 6])
check("set_disjoint", a.isdisjoint({10, 20}), True)
check("set_not_disjoint", a.isdisjoint({4, 10}), False)
check("set_empty_issubset", set() <= a, True)
check("set_empty_isdisjoint", set().isdisjoint(a), True)
check("set_equal_other_order", {1, 2, 3} == {3, 2, 1}, True)
check("set_eq_list", {1, 2} == [1, 2], False)
check("set_eq_frozenset", {1, 2} == frozenset({1, 2}), True)

# Mutating methods return None.
m = {1, 2}
ret = m.add(3)
check("set_add_returns_none", ret, None)
check("set_after_add", srt(m), [1, 2, 3])
ret = m.discard(2)
check("set_discard_returns_none", ret, None)
check("set_after_discard", srt(m), [1, 3])
m.discard(99)
check("set_discard_absent", srt(m), [1, 3])
ret = m.update([4, 5], {5, 6})
check("set_update_returns_none", ret, None)
check("set_after_update", srt(m), [1, 3, 4, 5, 6])
ret = m.intersection_update([3, 4, 5, 7])
check("set_intersection_update_returns_none", ret, None)
check("set_after_intersection_update", srt(m), [3, 4, 5])
m.difference_update([5, 6])
check("set_after_difference_update", srt(m), [3, 4])
m.symmetric_difference_update([4, 8])
check("set_after_symdiff_update", srt(m), [3, 8])
m.clear()
check("set_after_clear", m, set())
check("set_clear_returns_none", m == set(), True)

# In-place operators on set.
x = {1, 2, 3}
alias = x
x |= {4}
check("set_ior", srt(x), [1, 2, 3, 4])
check("set_ior_identity", x is alias, True)
x &= {2, 4, 6}
check("set_iand", srt(x), [2, 4])
x -= {2}
check("set_isub", srt(x), [4])
x ^= {4, 9}
check("set_ixor", srt(x), [9])

# Set operators with non-set iterables fail for operands but methods accept iterables.
check("set_union_accepts_list", srt({1}.union([2, 2, 3])), [1, 2, 3])
check("set_intersection_accepts_list", srt({1, 2, 3}.intersection([2, 3, 4])), [2, 3])
check("set_difference_accepts_list", srt({1, 2, 3}.difference([1])), [2, 3])
try:
    _ = {1} | [2]
except TypeError as exc:
    check("set_or_list_typeerror", type(exc).__name__, "TypeError")
    print("INFO set_or_list", str(exc))

# Frozenset basics and operators.
fs1 = frozenset([3, 1, 2])
fs2 = frozenset([2, 3, 4])
check("frozenset_type", type(fs1).__name__, "frozenset")
check("frozenset_sorted", srt(fs1), [1, 2, 3])
check("frozenset_dedup", len(frozenset([1, 1, 2])), 2)
check("frozenset_union_type", type(fs1 | fs2).__name__, "frozenset")
check("frozenset_intersection_type", type(fs1 & fs2).__name__, "frozenset")
check("frozenset_diff_type", type(fs1 - fs2).__name__, "frozenset")
check("frozenset_symdiff_type", type(fs1 ^ fs2).__name__, "frozenset")
check("frozenset_union_values", srt(fs1 | fs2), [1, 2, 3, 4])
check("frozenset_intersection_values", srt(fs1 & fs2), [2, 3])
check("frozenset_difference_values", srt(fs1 - fs2), [1])
check("frozenset_symdiff_values", srt(fs1 ^ fs2), [1, 4])
check("frozenset_subset", frozenset([1]) <= fs1, True)
check("frozenset_method_union_type", type(fs1.union({9})).__name__, "frozenset")
check("frozenset_method_union_values", srt(fs1.union([9])), [1, 2, 3, 9])
check("frozenset_copy_same", fs1.copy() == fs1, True)
check("frozenset_copy_is_self", fs1.copy() is fs1, True)
check("frozenset_bool_empty", bool(frozenset()), False)
check("frozenset_bool_nonempty", bool(fs1), True)

# Mixed operators between set and frozenset.
mix_set = {1, 2}
mix_fs = frozenset([2, 3])
check("frozenset_or_set_type", type(mix_fs | mix_set).__name__, "frozenset")
check("set_or_frozenset_type", type(mix_set | mix_fs).__name__, "set")
check("frozenset_and_set_type", type(mix_fs & mix_set).__name__, "frozenset")
check("set_and_frozenset_type", type(mix_set & mix_fs).__name__, "set")
check("frozenset_or_set_values", srt(mix_fs | mix_set), [1, 2, 3])
check("set_or_frozenset_values", srt(mix_set | mix_fs), [1, 2, 3])
check("set_eq_frozenset", mix_set == frozenset([2, 1]), True)
check("frozenset_eq_set", mix_fs == {3, 2}, True)

# frozenset is hashable and usable as key/member.
d = {frozenset([1, 2]): "pair"}
check("frozenset_dict_key", d[frozenset([2, 1])], "pair")
check("frozenset_dict_key_other", d.get(frozenset([1, 3])), None)
nested = {frozenset([1, 2]), frozenset([2, 1]), frozenset([3])}
check("set_of_frozensets", len(nested), 2)
check("frozenset_hash_stability", hash(frozenset([1, 2])) == hash(frozenset([2, 1])), True)

# Sets are unhashable.
try:
    _ = { {1, 2} }
except TypeError as exc:
    check("set_unhashable", type(exc).__name__, "TypeError")
    print("INFO set_unhashable", str(exc))
try:
    _ = {1: 2}[{1}]
except TypeError as exc:
    check("set_dict_key_unhashable", type(exc).__name__, "TypeError")

# Deduplication helpers and conversions.
nums = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3]
unique_sorted = sorted(set(nums))
check("dedup_sorted", unique_sorted, [1, 2, 3, 4, 5, 6, 9])
check("dedup_count", len(set(nums)), 7)
check("set_from_dict_keys", srt(set({"b": 1, "a": 2})), ["a", "b"])
check("frozenset_from_str", srt(frozenset("abcab")), ["a", "b", "c"])
check("list_from_set_sorted", sorted(set("hello")), ["e", "h", "l", "o"])

# Set comprehension and set operations preserving invariants.
even = {n for n in range(10) if n % 2 == 0}
div3 = {n for n in range(10) if n % 3 == 0}
check("setcomp_values", srt(even), [0, 2, 4, 6, 8])
check("setcomp_intersection", srt(even & div3), [0, 6])
check("setcomp_union", srt(even | div3), [0, 2, 3, 4, 6, 8, 9])
check("setcomp_diff", srt(even - div3), [2, 4, 8])

# Symmetric difference identity: a ^ b == (a - b) | (b - a).
check("symdiff_identity", (a ^ b) == ((a - b) | (b - a)), True)
# Union size identity: |a| + |b| - |a&b| == |a|b|.
check("size_identity", len(a) + len(b) - len(a & b), len(a | b))

# Pop removes some element and reduces length.
p = {10}
check("pop_single", p.pop(), 10)
check("pop_single_empty", p, set())
try:
    set().pop()
except KeyError as exc:
    check("pop_empty_keyerror", type(exc).__name__, "KeyError")
    print("INFO pop_empty", str(exc))

# Set update methods with self / duplicate input.
q = {1, 2}
q.update(q)
check("update_self", srt(q), [1, 2])
q.symmetric_difference_update(q)
check("symdiff_update_self_empty", q, set())

# Set operators with subclasses? Basic: frozenset is not subclass of set.
check("frozenset_not_set_subclass", issubclass(frozenset, set), False)
check("set_frozenset_both_abc", (isinstance({1}, set), isinstance(fs1, frozenset)), (True, True))
print("SUMMARY passed=%d failed=%d" % (passed, failed))
