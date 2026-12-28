# Tier 1: list literals, indexing, slicing, mutation and methods.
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


check("literal", [1, 2, 3], [1, 2, 3])
check("empty", [], [])
check("mixed_types", [1, "two", 3.0, True, None], [1, "two", 3.0, True, None])
check("nested", [[1, 2], [3, [4]]], [[1, 2], [3, [4]]])
check("list_from_range", list(range(5)), [0, 1, 2, 3, 4])
check("list_from_str", list("abc"), ["a", "b", "c"])
check("list_from_tuple", list((1, 2, 3)), [1, 2, 3])
check("len", len([10, 20, 30]), 3)
check("len_empty", len([]), 0)
check("index_0", [10, 20, 30][0], 10)
check("index_neg", [10, 20, 30][-1], 30)
check("index_neg2", [10, 20, 30][-2], 20)
check("slice_basic", [0, 1, 2, 3, 4][1:4], [1, 2, 3])
check("slice_start", [0, 1, 2, 3, 4][3:], [3, 4])
check("slice_end", [0, 1, 2, 3, 4][:2], [0, 1])
check("slice_neg", [0, 1, 2, 3, 4][-2:], [3, 4])
check("slice_step", [0, 1, 2, 3, 4, 5][::2], [0, 2, 4])
check("slice_reverse", [0, 1, 2, 3][::-1], [3, 2, 1, 0])
check("slice_copy_independent", [1, 2][:], [1, 2])
check("concat", [1, 2] + [3, 4], [1, 2, 3, 4])
check("repeat", [0] * 4, [0, 0, 0, 0])
check("repeat_zero", [1, 2] * 0, [])
check("in_true", 2 in [1, 2, 3], True)
check("in_false", 9 in [1, 2, 3], False)
check("not_in", 9 not in [1, 2, 3], True)
check("eq", [1, 2, 3] == [1, 2, 3], True)
check("neq", [1, 2] == [2, 1], False)
check("lt_lex", [1, 2, 3] < [1, 2, 4], True)
check("lt_prefix", [1, 2] < [1, 2, 0], True)

a = [1, 2, 3]
a.append(4)
check("append", a, [1, 2, 3, 4])
a.extend([5, 6])
check("extend", a, [1, 2, 3, 4, 5, 6])
a.extend("ab")
check("extend_str", a, [1, 2, 3, 4, 5, 6, "a", "b"])
a.remove(3)
check("remove", a, [1, 2, 4, 5, 6, "a", "b"])
popped = a.pop()
check("pop_default", popped, "b")
check("pop_after", a, [1, 2, 4, 5, 6, "a"])
popped_idx = a.pop(2)
check("pop_index", popped_idx, 4)
check("pop_index_after", a, [1, 2, 5, 6, "a"])
a.insert(0, 0)
check("insert_front", a, [0, 1, 2, 5, 6, "a"])
a.insert(2, 99)
check("insert_middle", a, [0, 1, 99, 2, 5, 6, "a"])
a.insert(100, "end")
check("insert_end", a, [0, 1, 99, 2, 5, 6, "a", "end"])
idx = a.index(5)
check("index_method", idx, 4)
check("count_method", [1, 2, 1, 2, 1].count(1), 3)

b = [3, 1, 2]
result = b.sort()
check("sort_returns_none", result, None)
check("sort_ascending", b, [1, 2, 3])
b.sort(reverse=True)
check("sort_reverse", b, [3, 2, 1])
b.reverse()
check("reverse", b, [1, 2, 3])

c = [1, 2, 3]
c[1] = 20
check("setitem", c, [1, 20, 3])
c[-1] = 30
check("setitem_neg", c, [1, 20, 30])
c[0:2] = [100, 200, 300]
check("slice_assign_grow", c, [100, 200, 300, 30])
c[1:3] = []
check("slice_assign_shrink", c, [100, 30])
del c[0]
check("del_index", c, [30])
del c[:]
check("del_slice_all", c, [])

copy_src = [1, 2]
copy_dst = copy_src[:]
copy_dst.append(3)
check("copy_independent_src", copy_src, [1, 2])
check("copy_independent_dst", copy_dst, [1, 2, 3])

alias = copy_src
alias.append(9)
check("alias_mutates", copy_src, [1, 2, 9])
check("is_alias", alias is copy_src, True)

nested = [[1], [2]]
nested[0].append(10)
check("nested_mutation", nested, [[1, 10], [2]])

shared = [0] * 3
shared[1] = 5
check("repeat_mutation", shared, [0, 5, 0])

check("sum_list", sum([1, 2, 3, 4]), 10)
check("min_list", min([3, 1, 2]), 1)
check("max_list", max([3, 1, 2]), 3)
check("reversed_list", list(reversed([1, 2, 3])), [3, 2, 1])
check("sorted_returns_new", sorted([3, 1, 2]), [1, 2, 3])
orig = [3, 1, 2]
sorted_orig = sorted(orig)
check("sorted_does_not_mutate", orig, [3, 1, 2])
check("sorted_result", sorted_orig, [1, 2, 3])

matrix = [[1, 2], [3, 4]]
rows = []
for row in matrix:
    acc = 0
    for v in row:
        acc += v
    rows.append(acc)
check("nested_loops", rows, [3, 7])

check("list_type", type([]).__name__, "list")
check("list_bool_empty", bool([]), False)
check("list_bool_nonempty", bool([0]), True)
check("repr_nested", repr([1, "a", [True, None]]), "[1, 'a', [True, None]]")
print("SUMMARY passed=%d failed=%d" % (passed, failed))
