# Tier 1: dict literals, lookup, insertion order, update, pop, deletion.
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


check("literal", {"a": 1, "b": 2}, {"a": 1, "b": 2})
check("empty", {}, {})
check("int_keys", {1: "one", 2: "two"}, {1: "one", 2: "two"})
check("mixed_keys", {"x": 1, 2: "y", (3, 4): True}, {"x": 1, 2: "y", (3, 4): True})
check("nested_values", {"a": [1, 2], "b": {"c": 3}}, {"a": [1, 2], "b": {"c": 3}})
check("from_pairs", dict([("a", 1), ("b", 2)]), {"a": 1, "b": 2})
check("from_kwargs", dict(a=1, b=2), {"a": 1, "b": 2})
check("dict_zip", dict(zip(["a", "b"], [1, 2])), {"a": 1, "b": 2})
check("len", len({"a": 1, "b": 2, "c": 3}), 3)
check("len_empty", len({}), 0)
check("lookup", {"a": 1, "b": 2}["b"], 2)
check("lookup_int", {1: "one"}[1], "one")
check("lookup_tuple_key", {(1, 2): "pair"}[(1, 2)], "pair")
check("in_key", "a" in {"a": 1}, True)
check("in_key_false", "z" in {"a": 1}, False)
check("not_in", "z" not in {"a": 1}, True)
check("get_present", {"a": 1}.get("a"), 1)
check("get_missing", {"a": 1}.get("z"), None)
check("get_default", {"a": 1}.get("z", 99), 99)
check("get_present_default", {"a": 1}.get("a", 99), 1)
check("pop_present", {"a": 1, "b": 2}.pop("a"), 1)
check("pop_default_missing", {"a": 1}.pop("z", -1), -1)

d = {"a": 1, "b": 2}
d["c"] = 3
check("insert", d, {"a": 1, "b": 2, "c": 3})
d["a"] = 10
check("overwrite", d, {"a": 10, "b": 2, "c": 3})
del d["b"]
check("delete", d, {"a": 10, "c": 3})
check("keys_order", list(d.keys()), ["a", "c"])
check("values_order", list(d.values()), [10, 3])
check("items_order", list(d.items()), [("a", 10), ("c", 3)])
check("keys_type", type(d.keys()).__name__, "dict_keys")
check("items_to_list", list({"x": 1, "y": 2}.items()), [("x", 1), ("y", 2)])

reinserted = {"a": 1, "b": 2, "c": 3}
reinserted["a"] = 99
check("overwrite_keeps_order", list(reinserted.keys()), ["a", "b", "c"])
del reinserted["a"]
reinserted["a"] = 1
check("delete_reinsert_moves_end", list(reinserted.keys()), ["b", "c", "a"])

pairs = dict(["ab", "cd"])
check("dict_from_strings", pairs, {"a": "b", "c": "d"})

base = {"a": 1, "b": 2}
base.update({"b": 20, "c": 30})
check("update_dict", base, {"a": 1, "b": 20, "c": 30})
base.update([("d", 40)])
check("update_pairs", base, {"a": 1, "b": 20, "c": 30, "d": 40})
base.update(e=50)
check("update_kwargs", base["e"], 50)

copy_src = {"a": [1]}
copy_dst = copy_src.copy()
copy_dst["a"].append(2)
check("copy_shallow_aliases_value", copy_src["a"], [1, 2])
check("copy_distinct_dict", copy_dst is copy_src, False)

check("setdefault_missing", {}.setdefault("k", 5), 5)
tmp = {"k": 1}
check("setdefault_present", tmp.setdefault("k", 5), 1)
check("setdefault_present_value", tmp, {"k": 1})
check("setdefault_inserts", tmp.setdefault("j", 2), 2)
check("setdefault_inserted", tmp["j"], 2)

m = {"a": 1}
m2 = m
m2["b"] = 2
check("alias_mutation", m, {"a": 1, "b": 2})
check("alias_identity", m is m2, True)

check("equality_ignores_order", {"a": 1, "b": 2} == {"b": 2, "a": 1}, True)
check("nested_eq", {"a": {"b": [1, 2]}} == {"a": {"b": [1, 2]}}, True)
check("not_equal", {"a": 1} == {"a": 2}, False)
check("bool_empty", bool({}), False)
check("bool_nonempty", bool({"a": 0}), True)

# Iterating a dict yields keys in insertion order.
acc = []
for key in {"z": 1, "a": 2, "m": 3}:
    acc.append(key)
check("iteration_order", acc, ["z", "a", "m"])

sums = []
for k, v in {"one": 1, "two": 2}.items():
    sums.append(k + str(v))
check("items_unpack", sums, ["one1", "two2"])

# Dict of counts.
words = ["a", "b", "a", "c", "a", "b"]
counts = {}
for w in words:
    counts[w] = counts.get(w, 0) + 1
check("count_dict", counts, {"a": 3, "b": 2, "c": 1})
check("count_keys", list(counts.keys()), ["a", "b", "c"])

# Common key errors via try/except.
try:
    _ = {"a": 1}["missing"]
except KeyError as exc:
    check("keyerror_type", type(exc).__name__, "KeyError")
    check("keyerror_arg", exc.args, ("missing",))

try:
    {}.pop("nope")
except KeyError as exc:
    check("pop_keyerror", exc.args, ("nope",))

# Nested structures.
users = {"alice": {"age": 30}, "bob": {"age": 25}}
users["alice"]["age"] += 1
check("nested_update", users["alice"]["age"], 31)
check("dict_type", type({}).__name__, "dict")
check("dict_bool_type", isinstance({}, dict), True)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
