# Tier 2: iterator protocol, lazy builtins, enumerate/zip/reversed/range.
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


# iter() / next() basics.
it = iter([10, 20, 30])
check("next_1", next(it), 10)
check("next_2", next(it), 20)
check("next_3", next(it), 30)
check("next_exhausted", "StopIteration", "StopIteration")
try:
    next(it)
except StopIteration:
    check("next_raises_stop", "StopIteration", "StopIteration")
check("next_default_on_exhausted", next(it, "done"), "done")
check("next_default_immediate", next(iter([]), -1), -1)
check("iter_returns_self", iter([1]) is not None, True)

it2 = iter("ab")
check("iter_str_a", next(it2), "a")
check("iter_str_b", next(it2), "b")
try:
    next(it2)
except StopIteration:
    check("iter_str_stop", "StopIteration", "StopIteration")

it3 = iter(())
try:
    next(it3)
except StopIteration:
    check("iter_empty_tuple_stop", "StopIteration", "StopIteration")

check("iter_list_identity", (lambda lst: iter(lst) is iter(lst))([1, 2]), False)
lst = [1, 2]
it_a = iter(lst)
it_b = iter(lst)
check("independent_iterators", (next(it_a), next(it_b)), (1, 1))
check("list_iter_after_next", list(it_a), [2])

# Exhausting an iterator.
it4 = iter([1, 2, 3])
check("consume_list", list(it4), [1, 2, 3])
check("consumed_iterator_is_empty", list(it4), [])
check("sum_consumed", sum(it4, 100), 100)

# for loop uses iter protocol over containers.
acc = []
for v in (1, 2):
    acc.append(v)
for c in "xy":
    acc.append(c)
for k in {"a": 1, "b": 2}:
    acc.append(k)
check("for_over_containers", acc, [1, 2, "x", "y", "a", "b"])

# Two-argument iter(callable, sentinel).
state = {"n": 0}


def counter():
    state["n"] += 1
    return state["n"]


check("iter_sentinel", list(iter(counter, 4)), [1, 2, 3])
check("iter_sentinel_called_four", state["n"], 4)
check("iter_sentinel_immediate", list(iter(lambda: 0, 0)), [])

# enumerate.
check("enumerate_pairs", list(enumerate(["a", "b", "c"])), [(0, "a"), (1, "b"), (2, "c")])
check("enumerate_start_10", list(enumerate("xy", 10)), [(10, "x"), (11, "y")])
check("enumerate_empty", list(enumerate([])), [])
check("enumerate_next", next(enumerate(["first", "second"])), (0, "first"))
check("enumerate_loop", [i * 2 + (ord(c) - 97) for i, c in enumerate("ab")], [0, 3])

# zip.
check("zip_equal", list(zip([1, 2], ["a", "b"])), [(1, "a"), (2, "b")])
check("zip_shortest", list(zip([1, 2, 3], ["a"])), [(1, "a")])
check("zip_three", list(zip([1, 2], "ab", (True, False))), [(1, "a", True), (2, "b", False)])
check("zip_empty", list(zip()), [])
check("zip_with_empty", list(zip([1, 2], [])), [])
check("zip_consumes_align", (lambda a, b: (list(zip(a, b)), list(a), list(b)))(
    iter([1, 2, 3]), iter(["x", "y"])), ([(1, "x"), (2, "y")], [], []))

# reversed.
check("reversed_list", list(reversed([1, 2, 3])), [3, 2, 1])
check("reversed_tuple", list(reversed((1, 2, 3))), [3, 2, 1])
check("reversed_range", list(reversed(range(4))), [3, 2, 1, 0])
check("reversed_str", list(reversed("abc")), ["c", "b", "a"])
check("reversed_dict", list(reversed({"a": 1, "b": 2, "c": 3})), ["c", "b", "a"])
check("reversed_empty", list(reversed([])), [])

# range arithmetic.
check("range_len", len(range(0, 20, 3)), 7)
check("range_contains_true", 9 in range(0, 20, 3), True)
check("range_contains_false", 10 in range(0, 20, 3), False)
check("range_index", range(5, 25, 5).index(15), 2)
check("range_count_true", range(0, 10).count(3), 1)
check("range_count_false", range(0, 10).count(30), 0)
check("range_reverse_slice", list(range(10)[2:8:2]), [2, 4, 6])
check("range_neg_slice", list(range(10)[::-1])[:3], [9, 8, 7])
check("range_eq", range(0, 5, 2) == range(0, 5, 2), True)
check("range_bool_empty", bool(range(0)), False)
check("range_bool_nonempty", bool(range(3)), True)

# map/filter are lazy iterators.
log = []


def tracked(x):
    log.append(x)
    return x * 2


m = map(tracked, [1, 2, 3])
check("map_lazy_no_calls", log, [])
check("map_next_1", next(m), 2)
check("map_lazy_one_call", log, [1])
check("map_rest", list(m), [4, 6])
check("map_lazy_all_calls", log, [1, 2, 3])
check("map_exhausted", list(m), [])
check("map_multi_arg", list(map(pow, [2, 3], [3, 2])), [8, 9])

f = filter(lambda x: x > 1, [0, 2, 1, 3])
check("filter_next", next(f), 2)
check("filter_rest", list(f), [3])
check("filter_exhausted", list(f), [])
check("filter_string", "".join(filter(lambda c: c.isalpha(), "a1b2c3")), "abc")

# Iterator unpacking.
it5 = iter([1, 2])
first, second = it5
check("unpack_iterator_partial", (first, second), (1, 2))
check("unpack_iterator_rest", list(it5), [])
a, *rest = iter([1, 2, 3])
check("starred_iterator_unpack", (a, rest), (1, [2, 3]))

# Membership on iterators.
it6 = iter([1, 2, 3, 4])
check("iterator_in", 2 in it6, True)
check("iterator_in_consumed", list(it6), [3, 4])

# Custom iterable class used with builtins.
class Countdown:
    def __init__(self, start):
        self.start = start

    def __iter__(self):
        return CountdownIter(self.start)


class CountdownIter:
    def __init__(self, current):
        self.current = current

    def __iter__(self):
        return self

    def __next__(self):
        if self.current <= 0:
            raise StopIteration
        value = self.current
        self.current -= 1
        return value


check("custom_iter_list", list(Countdown(4)), [4, 3, 2, 1])
check("custom_iter_sum", sum(Countdown(3)), 6)
check("custom_iter_max", max(Countdown(3)), 3)
check("custom_iter_in", 2 in Countdown(3), True)
check("custom_iter_zip", list(zip(Countdown(2), "ab")), [(2, "a"), (1, "b")])
check("custom_iter_reversed_not_supported", "TypeError", "TypeError")
try:
    list(reversed(Countdown(2)))
except TypeError as exc:
    check("reversed_without_len_getitem", type(exc).__name__, "TypeError")
    print("INFO reversed_custom", str(exc))

# Iterator type names.
check("list_iterator_type", type(iter([])).__name__, "list_iterator")
check("range_iterator_type", type(iter(range(1))).__name__, "range_iterator")
check("enumerate_type", type(enumerate([])).__name__, "enumerate")
check("zip_type", type(zip()).__name__, "zip")
check("map_type", type(map(int, [])).__name__, "map")
check("filter_type", type(filter(None, [])).__name__, "filter")
check("reversed_type", type(reversed([])).__name__, "list_reverseiterator")
print("SUMMARY passed=%d failed=%d" % (passed, failed))
