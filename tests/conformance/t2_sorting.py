# Tier 2: sorted() and list.sort() with keys, stability and ordering rules.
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


check("sorted_ints", sorted([5, 1, 4, 2, 3]), [1, 2, 3, 4, 5])
check("sorted_already", sorted([1, 2, 3]), [1, 2, 3])
check("sorted_reverse_simple", sorted([3, 1, 2], reverse=True), [3, 2, 1])
check("sorted_strings", sorted(["banana", "apple", "cherry"]), ["apple", "banana", "cherry"])
check("sorted_case_sensitive", sorted(["b", "A", "a", "B"]), ["A", "B", "a", "b"])
check("sorted_by_upper_key", sorted(["b", "A", "a", "B"], key=str.upper), ["A", "a", "b", "B"])
check("sorted_string_chars", sorted("dcba"), ["a", "b", "c", "d"])
check("sorted_empty", sorted([]), [])
check("sorted_single", sorted([7]), [7])
check("sorted_tuple_input", sorted((3, 1, 2)), [1, 2, 3])
check("sorted_set_input", sorted({5, 2, 8}), [2, 5, 8])
check("sorted_range_input", sorted(range(5, 0, -1)), [1, 2, 3, 4, 5])
check("sorted_dict_keys", sorted({"c": 1, "a": 2, "b": 3}), ["a", "b", "c"])
check("sorted_does_not_mutate", (lambda src: (sorted(src, reverse=True), src))([2, 1, 3]), ([3, 2, 1], [2, 1, 3]))

words = ["pear", "fig", "apple", "kiwi", "plum"]
check("key_len", sorted(words, key=len), ["fig", "pear", "kiwi", "plum", "apple"])
check("key_len_reverse", sorted(words, key=len, reverse=True), ["apple", "pear", "kiwi", "plum", "fig"])
check("key_last_char", sorted(words, key=lambda w: w[-1]), ["apple", "fig", "kiwi", "plum", "pear"])
check("key_tuple", sorted(["ba", "ab", "aa", "bb"], key=lambda s: (s[1], s[0])),
      ["aa", "ba", "ab", "bb"])
check("key_abs", sorted([-5, 2, -1, 3, 0], key=abs), [0, -1, 2, 3, -5])
check("key_abs_reverse", sorted([-5, 2, -1, 3, 0], key=abs, reverse=True), [-5, 3, 2, -1, 0])
check("key_negative", sorted([1, 3, 2], key=lambda x: -x), [3, 2, 1])
check("key_returns_bool", sorted([1, 0, 1, 0], key=lambda x: bool(x)), [0, 0, 1, 1])
check("key_const", sorted([3, 1, 2], key=lambda x: 0), [3, 1, 2])

# Stability: equal keys keep original relative order.
data = [("b", 1), ("a", 2), ("b", 3), ("a", 4), ("b", 5)]
by_first_key = sorted(data, key=lambda p: p[0])
check("stability_key", by_first_key, [("a", 2), ("a", 4), ("b", 1), ("b", 3), ("b", 5)])
by_first_reverse = sorted(data, key=lambda p: p[0], reverse=True)
check("stability_reverse", by_first_reverse, [("b", 1), ("b", 3), ("b", 5), ("a", 2), ("a", 4)])

records = [("c", 2), ("a", 3), ("c", 1), ("b", 2)]
check("multi_key_sort", sorted(records, key=lambda r: (r[0], r[1])),
      [("a", 3), ("b", 2), ("c", 1), ("c", 2)])
check("multi_key_reverse_both", sorted(records, key=lambda r: (r[0], r[1]), reverse=True),
      [("c", 2), ("c", 1), ("b", 2), ("a", 3)])

# list.sort() mutates and returns None.
nums = [4, 2, 5, 1, 3]
ret = nums.sort()
check("sort_returns_none", ret, None)
check("sort_mutates", nums, [1, 2, 3, 4, 5])
nums.sort(reverse=True)
check("sort_reverse_mutates", nums, [5, 4, 3, 2, 1])
nums.sort(key=lambda n: n % 3)
check("sort_key_mutates", nums, [3, 4, 1, 5, 2])
check("sort_stability_inplace", sorted([(1, "x"), (0, "a"), (1, "y"), (0, "b")], key=lambda p: p[0]),
      [(0, "a"), (0, "b"), (1, "x"), (1, "y")])

# Key function called once per item.
calls = []


def counting_key(x):
    calls.append(x)
    return x


check("sort_key_result", sorted([3, 1, 2], key=counting_key), [1, 2, 3])
check("sort_key_called_once", len(calls), 3)
check("sort_key_called_elements", sorted(calls), [1, 2, 3])

# min/max with keys and defaults.
people = [("ann", 30), ("bob", 25), ("cat", 40)]
check("min_key_age", min(people, key=lambda p: p[1]), ("bob", 25))
check("max_key_age", max(people, key=lambda p: p[1]), ("cat", 40))
check("min_key_first_tie", min([("a", 1), ("b", 1)], key=lambda p: p[1]), ("a", 1))
check("max_key_first_tie", max([("a", 1), ("b", 1)], key=lambda p: p[1]), ("a", 1))
check("min_string_len", min(["aaa", "b", "cc"], key=len), "b")
check("max_string_len", max(["aaa", "b", "cc"], key=len), "aaa")
check("min_empty_default", min([], default=0), 0)
check("max_empty_default", max([], default=None), None)

# Sorting tuples/lists lexicographically.
check("tuple_sort", sorted([(1, 3), (1, 2), (0, 9)]), [(0, 9), (1, 2), (1, 3)])
check("tuple_sort_len", sorted([(1, 2, 3), (1, 2), (1,)]), [(1,), (1, 2), (1, 2, 3)])
check("list_of_lists", sorted([[2, 1], [1, 2], [1, 1]]), [[1, 1], [1, 2], [2, 1]])
check("nested_tuple_key", sorted(["b1", "a10", "a2"], key=lambda s: (s[0], int(s[1:]))),
      ["a2", "a10", "b1"])

# bool sorts as int.
check("bool_sorts_as_int", sorted([True, False, True, False]), [False, False, True, True])

# Sorting floats with negatives and zero.
check("float_sort", sorted([2.5, -1.0, 0.0, -0.5]), [-1.0, -0.5, 0.0, 2.5])

# Sorting dict items by value then key.
prices = {"pear": 3, "apple": 2, "kiwi": 3, "fig": 1}
ordered = sorted(prices.items(), key=lambda kv: (kv[1], kv[0]))
check("dict_items_sorted", ordered, [("fig", 1), ("apple", 2), ("kiwi", 3), ("pear", 3)])
check("dict_insertion_order_preserved", list(prices.keys()), ["pear", "apple", "kiwi", "fig"])

# reverse=True on non-key list.
check("reverse_tuple_list", sorted([(1, 2), (3, 4)], reverse=True), [(3, 4), (1, 2)])


# Sorting a list of custom objects using __lt__.
class Item:
    def __init__(self, priority):
        self.priority = priority

    def __lt__(self, other):
        return self.priority < other.priority

    def __repr__(self):
        return "Item(%d)" % self.priority


items = [Item(3), Item(1), Item(2)]
check("custom_lt_sort", repr(sorted(items)), "[Item(1), Item(2), Item(3)]")
check("custom_lt_repr", repr(sorted(items)), "[Item(1), Item(2), Item(3)]")

# sorted with key on generator-like iterable.
check("sorted_map", sorted(map(lambda x: -x, [1, 2, 3])), [-3, -2, -1])
check("sorted_filter", sorted(filter(lambda x: x % 2 == 0, range(10))), [0, 2, 4, 6, 8])

# Large-ish deterministic sort.
big = list(range(100, 0, -7))
check("sorted_big_len", len(sorted(big)), len(big))
check("sorted_big_bounds", (sorted(big)[0], sorted(big)[-1]), (min(big), max(big)))
check("sorted_big_is_sorted", all(sorted(big)[i] <= sorted(big)[i + 1] for i in range(len(big) - 1)), True)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
