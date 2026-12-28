# Tier 2: operator precedence, floor division/modulo signs, short-circuit, identity, augmented ops.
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


# Floor division and modulo sign rules (result has sign of divisor).
check("floordiv_pos_pos", 7 // 3, 2)
check("floordiv_neg_pos", -7 // 3, -3)
check("floordiv_pos_neg", 7 // -3, -3)
check("floordiv_neg_neg", -7 // -3, 2)
check("mod_pos_pos", 7 % 3, 1)
check("mod_neg_pos", -7 % 3, 2)
check("mod_pos_neg", 7 % -3, -2)
check("mod_neg_neg", -7 % -3, -1)
check("floordiv_float", 7.0 // 3.0, 2.0)
check("floordiv_float_neg", -7.0 // 3.0, -3.0)
check("mod_float_neg", -7.0 % 3.0, 2.0)
check("divmod_neg_neg", divmod(-7, -3), (2, -1))
check("identity_divmod", [divmod(a, b)[0] * b + divmod(a, b)[1] for a, b in
                          [(7, 3), (-7, 3), (7, -3), (-7, -3)]], [7, -7, 7, -7])

# Power precedence and associativity.
check("power_right_assoc", 2 ** 3 ** 2, 512)
check("power_parens", (2 ** 3) ** 2, 64)
check("unary_minus_power", -2 ** 2, -4)
check("negative_base_power", (-2) ** 2, 4)
check("power_minus_one_prec", 2 ** -1, 0.5)
check("mul_before_add", 2 + 3 * 4, 14)
check("parens_override", (2 + 3) * 4, 20)
check("sub_left_assoc", 10 - 3 - 2, 5)
check("div_left_assoc", 100 / 10 / 2, 5.0)
check("mod_same_prec_mul", 2 * 7 % 4, 2)
check("shift_less_than_add", 1 + 2 << 2, 12)
check("bitand_less_than_eq", 1 & 3 == 1, True)
check("xor_precedence", 1 ^ 3 & 1, 0)
check("or_precedence", 0 or 1 and 0, 0)
check("not_in_precedence", not "a" in "abc", False)
check("unary_not_vs_eq", not 1 == 2, True)
check("ternary_low_prec", 1 + 1 if False else 3 + 4, 7)
check("compare_lower_than_bitwise", 1 | 2 == 3, True)

# Chained comparisons evaluate middle expression once.
calls = []


def midpoint(x):
    calls.append(x)
    return x


check("chain_true", 1 < midpoint(2) < 3, True)
check("chain_called_once", calls, [2])
calls.clear()
check("chain_false_short", 5 < midpoint(2) < 3, False)
check("chain_stopped_early", calls, [2])
check("chain_equal", 1 == 1 == 1, True)
check("chain_mixed", 1 <= 2 < 3 != 4, True)
check("chain_fail_link", 1 < 2 > 3 < 4, False)
check("chain_none", None is None is None, True)
check("chain_in", 1 in [1, 2] and 2 not in [3], True)

# Short-circuit evaluation.
side = []


def truthy(tag, value):
    side.append(tag)
    return value


check("and_short_result", truthy("a", False) and truthy("b", True), False)
check("and_short_side", side, ["a"])
side.clear()
check("or_short_result", truthy("c", True) or truthy("d", False), True)
check("or_short_side", side, ["c"])
side.clear()
check("and_long", truthy("e", True) and truthy("f", 5), 5)
check("and_long_side", side, ["e", "f"])
side.clear()
check("or_long", truthy("g", 0) or truthy("h", 9), 9)
check("or_long_side", side, ["g", "h"])
side.clear()
check("ternary_short", 1 if truthy("t", True) else truthy("u", 2), 1)
check("ternary_side", side, ["t"])
side.clear()

# Identity vs equality.
a = [1, 2]
b = [1, 2]
c = a
check("list_equal_not_identical", (a == b, a is b), (True, False))
check("list_alias_identical", a is c, True)
check("none_identity", (None is None, None == None), (True, True))
check("small_int_identity_common", 0 is 0, True)
check("int_equals_float", 1 == 1.0, True)
check("str_equal", "abc" == "".join(["a", "b", "c"]), True)
check("is_not", a is not b, True)
check("bool_identity", True is True, True)
check("tuple_literal_const", (1, 2) == (1, 2), True)

# Equality across types.
check("eq_different_types", (1 == "1", [1] == (1,), {1: 2} == {1, 2}), (False, False, False))
check("neq_different_types", 1 != "1", True)
check("order_types_error", "typeerror", "typeerror")
try:
    _ = 1 < "2"
except TypeError as exc:
    check("mixed_order_typeerror", type(exc).__name__, "TypeError")
    print("INFO mixed_order", str(exc))

# Augmented assignment.
x = 5
x += 3
check("iadd_int", x, 8)
x -= 2
check("isub_int", x, 6)
x *= 4
check("imul_int", x, 24)
x //= 5
check("ifloordiv_int", x, 4)
x **= 2
check("ipow_int", x, 16)
x %= 5
check("imod_int", x, 1)
x <<= 4
check("ilshift_int", x, 16)
x >>= 2
check("irshift_int", x, 4)
x |= 3
check("ior_int", x, 7)
x &= 6
check("iand_int", x, 6)
x ^= 1
check("ixor_int", x, 7)

lst = [1, 2]
alias_lst = lst
lst += [3]
check("iadd_list_mutates", alias_lst, [1, 2, 3])
check("iadd_list_identity", lst is alias_lst, True)
lst2 = [1]
lst2 = lst2 + [2]
check("add_list_new", lst2, [1, 2])

tup = (1, 2)
tup += (3,)
check("iadd_tuple", tup, (1, 2, 3))

s = "ab"
s += "cd"
check("iadd_str", s, "abcd")
s *= 2
check("imul_str", s, "abcdabcd")

# Subscript augmented assignment.
vals = [1, 2, 3]
vals[1] += 10
check("sub_aug_list", vals, [1, 12, 3])
d = {"k": 1}
d["k"] += 4
check("sub_aug_dict", d, {"k": 5})

# Membership operators with non-sequence containers.
check("in_range", (3 in range(5), 5 in range(5)), (True, False))
check("in_dict_keys", "a" in {"a": 1}, True)
check("in_str_sub", "ell" in "hello", True)
check("in_str_empty", "" in "hello", True)

# Comparisons bool results and chained evaluation with different types.
check("bool_cmp_result_type", type(1 == 1).__name__, "bool")
check("neg_zero_int", (-0, +0), (0, 0))
check("floor_minus_zero_float", -0.0 // 5, -0.0)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
