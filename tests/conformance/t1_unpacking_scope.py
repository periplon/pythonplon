# Tier 1: assignment unpacking, starred targets, call unpacking, global/nonlocal, del.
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


# Basic unpacking.
a, b = 1, 2
check("pair_unpack", (a, b), (1, 2))
a, b = b, a
check("swap", (a, b), (2, 1))
x, y, z = [10, 20, 30]
check("list_unpack", (x, y, z), (10, 20, 30))
p, q = (5, 6)
check("tuple_unpack", (p, q), (5, 6))
c1, c2, c3 = "abc"
check("string_unpack", (c1, c2, c3), ("a", "b", "c"))
i1, i2 = range(2)
check("range_unpack", (i1, i2), (0, 1))
k1, v1 = ("key", "value")
check("tuple_pair_unpack", (k1, v1), ("key", "value"))

# Nested unpacking.
(a1, (b1, c1)) = (1, (2, 3))
check("nested_unpack", (a1, b1, c1), (1, 2, 3))
[(m, n), (o, p)] = [(1, 2), (3, 4)]
check("nested_list_unpack", (m, n, o, p), (1, 2, 3, 4))
d1, (d2, (d3, d4)) = (1, (2, (3, 4)))
check("deep_nested_unpack", (d1, d2, d3, d4), (1, 2, 3, 4))

# Starred targets.
first, *rest = [1, 2, 3, 4]
check("star_rest", (first, rest), (1, [2, 3, 4]))
*init, last = [1, 2, 3, 4]
check("star_init", (init, last), ([1, 2, 3], 4))
head, *mid, tail = "abcdef"
check("star_mid_str", (head, mid, tail), ("a", ["b", "c", "d", "e"], "f"))
only, *empty = [1]
check("star_empty", (only, empty), (1, []))
*all_items, = [1, 2]
check("star_only", all_items, [1, 2])
s1, *s2, s3 = (1, 2)
check("star_empty_mid", (s1, s2, s3), (1, [], 2))

# Unpack in for loops.
pairs = []
for left, right in [(1, 2), (3, 4)]:
    pairs.append(left + right)
check("for_unpack", pairs, [3, 7])
indexed = []
for idx, (letter, num) in enumerate([("a", 1), ("b", 2)]):
    indexed.append((idx, letter, num))
check("for_nested_unpack", indexed, [(0, "a", 1), (1, "b", 2)])
starred_loop = []
for first_item, *others in [[1, 2, 3], [4, 5]]:
    starred_loop.append((first_item, others))
check("for_star_unpack", starred_loop, [(1, [2, 3]), (4, [5])])

# Multiple assignment targets share the same object.
aa = bb = [1]
aa.append(2)
check("chained_assignment_alias", bb, [1, 2])
check("chained_assignment_is", aa is bb, True)
cc, dd = [0], [0]
cc.append(1)
check("separate_targets_no_alias", dd, [0])

# Argument unpacking in calls.
def three(a, b, c):
    return a, b, c


def sums(*args, **kwargs):
    total = sum(args)
    for value in kwargs.values():
        total += value
    return total


check("call_unpack_list", three(*[1, 2, 3]), (1, 2, 3))
check("call_unpack_tuple", three(*(4, 5, 6)), (4, 5, 6))
check("call_unpack_mixed", three(1, *(2, 3)), (1, 2, 3))
check("call_unpack_kwargs", three(**{"a": 7, "b": 8, "c": 9}), (7, 8, 9))
check("call_unpack_both", three(1, **{"b": 2, "c": 3}), (1, 2, 3))
check("call_varargs_unpack", sums(*[1, 2, 3]), 6)
check("call_kwargs_unpack", sums(**{"x": 4, "y": 5}), 9)
check("call_both_unpack", sums(1, *[2, 3], **{"z": 4}), 10)

# Building literals with unpacking.
check("list_literal_unpack", [0, *[1, 2], 3], [0, 1, 2, 3])
check("tuple_literal_unpack", (0, *(1, 2), 3), (0, 1, 2, 3))
check("set_literal_unpack", sorted({0, *[1, 2], 2}), [0, 1, 2])
check("dict_literal_unpack", {**{"a": 1}, "b": 2, **{"a": 3}}, {"a": 3, "b": 2})

# global statement.
g_value = 0


def set_global():
    global g_value
    g_value = 42


set_global()
check("global_write", g_value, 42)


def modify_global():
    global g_value
    g_value += 1


modify_global()
check("global_augassign", g_value, 43)


def read_global():
    return g_value


check("global_read", read_global(), 43)

# Without global, assignment creates a local.
g_value = 5


def shadow_global():
    g_value = 99
    return g_value


check("shadow_local", shadow_global(), 99)
check("shadow_did_not_change_global", g_value, 5)

# nonlocal through two levels.
def level1():
    total = 0

    def level2():
        nonlocal total

        def level3():
            nonlocal total
            total += 5

        level3()
        total += 1
        return total

    return level2()


check("nonlocal_two_levels", level1(), 6)


def make_accumulator(start):
    acc = start

    def add(n):
        nonlocal acc
        acc += n
        return acc

    return add


acc_fn = make_accumulator(10)
check("closure_acc_1", acc_fn(1), 11)
check("closure_acc_2", acc_fn(4), 15)

# del statements.
del_target = 5
del del_target
try:
    del_target
    check("del_name", "still exists", "deleted")
except NameError:
    check("del_name", "deleted", "deleted")

lst = [1, 2, 3, 4]
del lst[1]
check("del_list_element", lst, [1, 3, 4])
del lst[0:2]
check("del_list_slice", lst, [4])
dd = {"a": 1, "b": 2}
del dd["a"]
check("del_dict_key", dd, {"b": 2})


class Holder:
    pass


h = Holder()
h.attr = 1
del h.attr
check("del_attr", hasattr(h, "attr"), False)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
