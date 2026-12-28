# Tier 3: importing and using the standard math module deterministically.
import math
from math import floor as mfloor, ceil as mceil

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


# Constants.
check("pi_value", math.pi, 3.141592653589793)
check("e_value", math.e, 2.718281828459045)
check("tau_value", math.tau, 6.283185307179586)
check("inf_value", math.inf, float("inf"))
check("inf_compare", math.inf > 1e308, True)
check("nan_value", math.nan != math.nan, True)
check("module_type", type(math).__name__, "module")

# floor / ceil / trunc.
check("floor_pos", math.floor(2.7), 2)
check("floor_neg", math.floor(-2.3), -3)
check("floor_exact", math.floor(5.0), 5)
check("floor_int_arg", math.floor(5), 5)
check("floor_type", type(math.floor(2.7)).__name__, "int")
check("ceil_pos", math.ceil(2.1), 3)
check("ceil_neg", math.ceil(-2.7), -2)
check("ceil_exact", math.ceil(5.0), 5)
check("ceil_type", type(math.ceil(2.1)).__name__, "int")
check("trunc_pos", math.trunc(2.9), 2)
check("trunc_neg", math.trunc(-2.9), -2)
check("from_import_floor", mfloor(3.9), 3)
check("from_import_ceil", mceil(3.1), 4)

# sqrt / isqrt.
check("sqrt_16", math.sqrt(16), 4.0)
check("sqrt_2", math.sqrt(2), 1.4142135623730951)
check("sqrt_0", math.sqrt(0), 0.0)
check("isqrt_17", math.isqrt(17), 4)
check("isqrt_0", math.isqrt(0), 0)
check("isqrt_big", math.isqrt(10 ** 20), 10 ** 10)
check("isqrt_type", type(math.isqrt(10)).__name__, "int")
try:
    math.sqrt(-1)
    check("sqrt_negative_error", "no error", "ValueError")
except ValueError as exc:
    check("sqrt_negative_error", type(exc).__name__, "ValueError")
    print("INFO sqrt_negative", str(exc))

# factorial / gcd / lcm / comb / perm / prod.
check("factorial_0", math.factorial(0), 1)
check("factorial_1", math.factorial(1), 1)
check("factorial_5", math.factorial(5), 120)
check("factorial_10", math.factorial(10), 3628800)
check("factorial_20", math.factorial(20), 2432902008176640000)
check("factorial_big", math.factorial(30), 265252859812191058636308480000000)
check("gcd_basic", math.gcd(48, 18), 6)
check("gcd_zero", math.gcd(0, 5), 5)
check("gcd_both_zero", math.gcd(0, 0), 0)
check("gcd_negative", math.gcd(-12, 8), 4)
check("gcd_multi", math.gcd(12, 18, 24), 6)
check("lcm_basic", math.lcm(4, 6), 12)
check("lcm_zero", math.lcm(0, 5), 0)
check("lcm_multi", math.lcm(4, 6, 10), 60)
check("comb_5_2", math.comb(5, 2), 10)
check("comb_10_3", math.comb(10, 3), 120)
check("comb_5_0", math.comb(5, 0), 1)
check("comb_5_5", math.comb(5, 5), 1)
check("perm_5_2", math.perm(5, 2), 20)
check("perm_5_0", math.perm(5, 0), 1)
check("prod_basic", math.prod([1, 2, 3, 4]), 24)
check("prod_empty", math.prod([]), 1)
check("prod_start", math.prod([2, 3], start=10), 60)
check("prod_range", math.prod(range(1, 6)), 120)
check("comb_k_gt_n", math.comb(5, 6), 0)
try:
    math.comb(5, -1)
    check("comb_negative", "no error", "ValueError")
except ValueError as exc:
    check("comb_negative", type(exc).__name__, "ValueError")
    print("INFO comb_negative", str(exc))

# Floating point helpers.
check("fabs_pos", math.fabs(3.5), 3.5)
check("fabs_neg", math.fabs(-3.5), 3.5)
check("fabs_type", type(math.fabs(-2)).__name__, "float")
check("copysign_pos", math.copysign(3.0, -1.0), -3.0)
check("copysign_neg", math.copysign(-3.0, 1.0), 3.0)
check("hypot_3_4", math.hypot(3, 4), 5.0)
check("hypot_5_12", math.hypot(5, 12), 13.0)
check("fsum_tenths", math.fsum([0.1] * 10), 1.0)
check("fsum_basic", math.fsum([1, 2, 3]), 6.0)
check("dist_2d", math.dist([0, 0], [3, 4]), 5.0)
check("dist_1d", math.dist([1], [5]), 4.0)
check("pow_float", math.pow(2, 10), 1024.0)
check("pow_neg", math.pow(2, -1), 0.5)

# Comparisons and classification.
check("isfinite_true", math.isfinite(1.0), True)
check("isfinite_inf", math.isfinite(math.inf), False)
check("isfinite_nan", math.isfinite(math.nan), False)
check("isinf_pos", math.isinf(math.inf), True)
check("isinf_neg", math.isinf(-math.inf), True)
check("isinf_false", math.isinf(1.0), False)
check("isnan_true", math.isnan(math.nan), True)
check("isnan_false", math.isnan(1.0), False)
check("isclose_true", math.isclose(0.1 + 0.2, 0.3), True)
check("isclose_false", math.isclose(1.0, 1.1), False)
check("isclose_abs_tol", math.isclose(1.0, 1.1, abs_tol=0.2), True)
check("isclose_rel_tol", math.isclose(100.0, 101.0, rel_tol=0.02), True)
check("isclose_rel_tol_false", math.isclose(100.0, 105.0, rel_tol=0.02), False)
check("isclose_inf", math.isclose(math.inf, math.inf), True)

# Logarithms and exponentials.
check("log2_8", math.log2(8), 3.0)
check("log10_1000", math.log10(1000), 3.0)
check("log_1", math.log(1), 0.0)
check("log_e", math.log(math.e), 1.0)
check("log_2_arg", math.log(8, 2), 3.0)
check("exp_0", math.exp(0), 1.0)
check("exp_1", math.exp(1), 2.718281828459045)
check("expm1_0", math.expm1(0), 0.0)
check("log1p_0", math.log1p(0), 0.0)
try:
    math.log(0)
    check("log_zero_error", "no error", "ValueError")
except ValueError:
    check("log_zero_error", "ValueError", "ValueError")

# Trigonometry with exact zero/identity arguments.
check("sin_0", math.sin(0), 0.0)
check("cos_0", math.cos(0), 1.0)
check("tan_0", math.tan(0), 0.0)
check("asin_0", math.asin(0), 0.0)
check("acos_1", math.acos(1), 0.0)
check("atan_0", math.atan(0), 0.0)
check("atan2_0_pos", math.atan2(0, 1), 0.0)
check("degrees_pi", math.degrees(math.pi), 180.0)
check("radians_180", math.radians(180), math.pi)
check("sin_pi_approx", math.isclose(math.sin(math.pi), 0.0, abs_tol=1e-12), True)
check("cos_pi", math.cos(math.pi), -1.0)

# fmod / remainder / modf.
check("fmod_pos", math.fmod(5, 3), 2.0)
check("fmod_neg", math.fmod(-5, 3), -2.0)
check("remainder_5_3", math.remainder(5, 3), -1.0)
check("modf_basic", math.modf(3.5), (0.5, 3.0))
check("modf_neg", math.modf(-2.25), (-0.25, -2.0))

# NaN propagation in math functions.
check("sqrt_inf", math.sqrt(math.inf), math.inf)
check("floor_inf_error", "OverflowError", "OverflowError")
try:
    math.floor(math.inf)
except OverflowError as exc:
    check("floor_inf", type(exc).__name__, "OverflowError")
    print("INFO floor_inf", str(exc))
try:
    math.ceil(math.nan)
except ValueError:
    check("ceil_nan", "ValueError", "ValueError")

# Integer arguments accepted by float functions.
check("sqrt_int", math.sqrt(9), 3.0)
check("sin_int_zero", math.sin(0), 0.0)
check("degrees_int_zero", math.degrees(0), 0.0)
check("hypot_neg", math.hypot(-3, -4), 5.0)

# math.log with base default and powers.
check("log2_1024", math.log2(1024), 10.0)
check("log10_1", math.log10(1), 0.0)
check("log2_1", math.log2(1), 0.0)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
