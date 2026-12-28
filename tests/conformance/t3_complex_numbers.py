# Tier 3: complex numbers (literals, arithmetic, constructors, formatting, cmath).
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


# Literals and repr.
check("lit_j", repr(1j), "1j")
check("lit_neg_j", repr(-1j), "(-0-1j)")
check("lit_sum", repr(1 + 2j), "(1+2j)")
check("lit_sub", repr(1 - 2j), "(1-2j)")
check("lit_zero", repr(0j), "0j")
check("type_name", type(1j).__name__, "complex")
check("isinstance", isinstance(1 + 0j, complex), True)

# Constructor forms.
check("ctor_empty", repr(complex()), "0j")
check("ctor_one", repr(complex(3)), "(3+0j)")
check("ctor_two", repr(complex(1, 2)), "(1+2j)")
check("ctor_kw", repr(complex(real=1, imag=2)), "(1+2j)")
check("ctor_str", repr(complex("1+2j")), "(1+2j)")
check("ctor_str_paren", repr(complex(" (1-2j) ")), "(1-2j)")
check("ctor_str_j", repr(complex("j")), "1j")
check("ctor_str_negj", repr(complex("-j")), "-1j")
check("ctor_complex_copy", repr(complex(1 + 2j)), "(1+2j)")
check("ctor_complex_pair", repr(complex(1 + 2j, 3)), "(1+5j)")
check("ctor_neg_zero", repr(complex(1, -0.0)), "(1-0j)")
check("ctor_neg_real_zero", repr(complex(-0.0, 1)), "(-0+1j)")

# Arithmetic.
check("add", (1 + 2j) + (3 - 4j), 4 - 2j)
check("sub", (1 + 2j) - (3 - 4j), -2 + 6j)
check("mul", (1 + 2j) * (3 - 4j), 11 + 2j)
check("div", (1 + 2j) / (3 - 4j), -0.2 + 0.4j)
check("mixed_add", 2 + 1j, 2 + 1j)
check("mixed_mul", 2 * (1 + 2j), 2 + 4j)
check("unary_neg", -(1 + 2j), -1 - 2j)
check("unary_pos", +(1 + 2j), 1 + 2j)
check("pow_int2", (1 + 2j) ** 2, -3 + 4j)
check("pow_int3", (1 + 1j) ** 3, -2 + 2j)
check("pow_frac", (1 + 2j) ** 0.5, 1.272019649514069 + 0.7861513777574233j)
check("pow_real_complex", (2 + 0j) ** 0.5, 1.4142135623730951 + 0j)
check("pow_complex", (1 + 2j) ** (1 + 2j), -0.22251715680177267 + 0.10070913113607541j)
check("pow_neg_zero", (0j) ** 0, 1 + 0j)
check("float_neg_pow", (-1.0) ** 0.5, 6.123233995736766e-17 + 1j)
check("float_neg_cube", (-8.0) ** (1 / 3), 1.0000000000000002 + 1.7320508075688772j)

# Equality, hashing, truthiness.
check("eq_same", (1 + 2j) == (1 + 2j), True)
check("eq_real", (1 + 0j) == 1, True)
check("eq_float", complex(2, 0) == 2.0, True)
check("ne", (1 + 2j) != (1 + 3j), True)
check("hash_int", hash(1 + 0j) == hash(1), True)
check("hash_val", hash(1 + 2j), 2000007)
check("bool_zero", bool(0j), False)
check("bool_nonzero", bool(2j), True)

# Attributes and methods.
check("real", (1.5 + 2j).real, 1.5)
check("imag", (1.5 + 2j).imag, 2.0)
check("conjugate", (3 + 4j).conjugate(), 3 - 4j)
check("abs", abs(3 + 4j), 5.0)

# Error cases.
try:
    _ = 1j < 2j
    check("order_error", "no error", "TypeError")
except TypeError:
    check("order_error", "TypeError", "TypeError")
try:
    _ = 1 / 0j
    check("div_zero", "no error", "ZeroDivisionError")
except ZeroDivisionError:
    check("div_zero", "ZeroDivisionError", "ZeroDivisionError")
try:
    _ = complex("not a complex")
    check("parse_error", "no error", "ValueError")
except ValueError:
    check("parse_error", "ValueError", "ValueError")

# Formatting.
check("fmt_empty", format(1 + 2j), "(1+2j)")
check("fmt_f", format(1 + 2j, ".2f"), "1.00+2.00j")
check("fmt_imag", format(complex(0, -1), ".1f"), "0.0-1.0j")
check("fmt_width", format(1 + 2j, ">12.1f"), "    1.0+2.0j")
check("fmt_sign", format(1 + 2j, "+10.1f"), " +1.0+2.0j")

# cmath basics.
import cmath
check("cmath_sqrt", cmath.sqrt(-1), 1j)
check("cmath_phase", cmath.phase(1j), 1.5707963267948966)
check("cmath_polar", cmath.polar(-1), (1.0, 3.141592653589793))
check("cmath_rect", cmath.rect(1.0, 0.0), 1 + 0j)
check("cmath_exp", cmath.exp(0j), 1 + 0j)
check("cmath_log", cmath.log(1), 0j)
check("cmath_sin_imag", cmath.sin(1j), 1.1752011936438014j)
check("cmath_isfinite", cmath.isfinite(1 + 2j), True)
check("cmath_isnan", cmath.isnan(cmath.nan), True)

print("SUMMARY passed=%d failed=%d" % (passed, failed))
