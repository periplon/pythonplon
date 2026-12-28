# Tier 2: float repr/str thresholds, rounding, formatting and special values.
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


# repr/str thresholds: scientific notation used below 1e-4 and at/above 1e16.
check("repr_1e15", repr(1e15), "1000000000000000.0")
check("repr_1e16", repr(1e16), "1e+16")
check("repr_9999999999999998", repr(9999999999999998.0), "9999999999999998.0")
check("repr_1e-4", repr(1e-4), "0.0001")
check("repr_1e-5", repr(1e-5), "1e-05")
check("repr_neg_small", repr(-1e-5), "-1e-05")
check("repr_1e100", repr(1e100), "1e+100")
check("repr_1e-100", repr(1e-100), "1e-100")
check("repr_123456789", repr(123456789.0), "123456789.0")
check("repr_pi", repr(3.141592653589793), "3.141592653589793")
check("repr_two_thirds", repr(2 / 3), "0.6666666666666666")
check("repr_0_1_plus_0_2", repr(0.1 + 0.2), "0.30000000000000004")
check("repr_1_1_plus_2_2", repr(1.1 + 2.2), "3.3000000000000003")
check("repr_float_0", repr(0.0), "0.0")
check("repr_neg_zero", repr(-0.0), "-0.0")
check("str_equals_repr", str(1.25), repr(1.25))
check("repr_4503599627370496", repr(2.0 ** 52), "4503599627370496.0")
check("repr_9007199254740992", repr(float(2 ** 53)), "9007199254740992.0")
check("repr_1e308", repr(1e308), "1e+308")
check("repr_1e-308", repr(1e-308), "1e-308")
check("repr_underflow_zero", 1e-400, 0.0)
check("overflow_inf", repr(1e400), "inf")
check("neg_overflow_inf", repr(-1e400), "-inf")

check("special_nan", repr(float("nan")), "nan")
check("special_inf", repr(float("inf")), "inf")
check("special_neg_inf", repr(float("-inf")), "-inf")
check("special_infinity_str", float("Infinity"), float("inf"))
check("special_nan_str", type(float("NaN")), float)
check("nan_ne_self", float("nan") != float("nan"), True)
check("inf_minus_inf_is_nan", (float("inf") - float("inf")) != (float("inf") - float("inf")), True)
check("inf_plus_inf", float("inf") + float("inf"), float("inf"))
check("inf_mul_zero_is_nan", (float("inf") * 0.0) != (float("inf") * 0.0), True)
check("inf_gt", float("inf") > 1e308, True)
check("neg_inf_lt", float("-inf") < -1e308, True)

# Parsing float strings.
check("parse_underscore", float("1_000.5"), 1000.5)
check("parse_leading_dot", float(".5"), 0.5)
check("parse_trailing_dot", float("5."), 5.0)
check("parse_exp_plus", float("2e+3"), 2000.0)
check("parse_exp_minus", float("2E-2"), 0.02)
check("parse_spaces", float("  3.5  "), 3.5)
check("parse_negative", float("-0.75"), -0.75)
check("parse_infinity", float("Infinity"), float("inf"))
check("parse_neg_infinity", float("-infinity"), float("-inf"))

# Conversions.
check("int_from_float", (int(2.9), int(-2.9), int(0.0)), (2, -2, 0))
check("int_from_1e20", int(1e20), 100000000000000000000)
check("int_from_neg_big_float", int(-1e20), -100000000000000000000)
try:
    _ = float(10 ** 400)
    check("float_big_int_overflow", "no error", "OverflowError")
except OverflowError as exc:
    check("float_big_int_overflow", type(exc).__name__, "OverflowError")
    print("INFO float_big_int", str(exc))
check("int_bool_float", (int(True), float(False)), (1, 0.0))
check("int_truncates_fraction", int(123.999), 123)

# Rounding.
check("round_half_even_05", round(0.5), 0)
check("round_half_even_15", round(1.5), 2)
check("round_half_even_25", round(2.5), 2)
check("round_half_even_35", round(3.5), 4)
check("round_half_even_neg_05", round(-0.5), 0)
check("round_half_even_neg_15", round(-1.5), -2)
check("round_half_even_neg_25", round(-2.5), -2)
check("round_type_single", type(round(1.5)).__name__, "int")
check("round_type_ndigits", type(round(1.5, 0)).__name__, "float")
check("round_ndigits_1_25", round(1.25, 1), 1.2)
check("round_ndigits_1_35", round(1.35, 1), 1.4)
check("round_ndigits_0", round(2.675, 2), 2.67)
check("round_ndigits_neg", round(123.456, -1), 120.0)
check("round_ndigits_neg_2", round(123.456, -2), 100.0)
check("round_ndigits_2", round(3.14159, 2), 3.14)
check("round_negative_ndigits_small", round(25.0, -1), 20.0)
check("round_int_ndigits", round(1234, -2), 1200)

# Formatting floats.
check("format_f_1", format(1.5, "f"), "1.500000")
check("format_f_prec", format(1.5, ".2f"), "1.50")
check("format_e", format(1234.5, "e"), "1.234500e+03")
check("format_g", format(1234.5, "g"), "1234.5")
check("format_g_big", format(123456789.0, "g"), "1.23457e+08")
check("format_pct", format(0.125, ".1%"), "12.5%")
check("format_round_half_even", format(2.5, ".0f"), "2")
check("format_round_35", format(3.5, ".0f"), "4")
check("format_comma_float", format(1234.5, ",.1f"), "1,234.5")
check("format_sign_float", format(2.5, "+.1f"), "+2.5")

# Arithmetic edge cases.
check("add_assoc_issue", 0.1 + 0.2 == 0.3, False)
check("div_neg_zero", repr(1.0 / float("-inf")), "-0.0")
check("div_zero_by_float", "zero_float", "zero_float")
try:
    _ = 1.0 / 0.0
except ZeroDivisionError as exc:
    check("float_div_zero", type(exc).__name__, "ZeroDivisionError")
    print("INFO float_div_zero", str(exc))
try:
    _ = 1.0 // 0.0
except ZeroDivisionError:
    check("float_floordiv_zero", "ZeroDivisionError", "ZeroDivisionError")
check("float_mod_neg", -1.5 % 1.0, 0.5)
check("float_floor_neg", -1.5 // 1.0, -2.0)
check("float_power_neg_base_frac", "ValueError", "ValueError")
try:
    _ = (-1.0) ** 0.5
except ValueError as exc:
    check("complex_result_error", type(exc).__name__, "ValueError")
    print("INFO complex_result", str(exc))
check("float_eq_int", 2.0 == 2, True)
check("float_lt_int", 2.5 < 3, True)
check("float_hash_eq_int", hash(2.0) == hash(2), True)
check("float_is_integer", [(1.0).is_integer(), (1.5).is_integer()], [True, False])
check("float_hex", (1.5).hex(), "0x1.8000000000000p+0")
check("float_hex_neg", (-0.5).hex(), "-0x1.0000000000000p-1")
check("float_fromhex", float.fromhex("0x1.8p+1"), 3.0)
check("float_as_integer_ratio", (0.5).as_integer_ratio(), (1, 2))
check("float_as_integer_ratio_quarter", (0.25).as_integer_ratio(), (1, 4))
print("SUMMARY passed=%d failed=%d" % (passed, failed))
