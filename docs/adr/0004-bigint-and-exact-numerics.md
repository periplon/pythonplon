# ADR 0004: Exact big integers and Python numeric semantics

## Status
Accepted

## Context
Blood provides fixed-width checked integers (`i8..i64`, `u8..u64`). Python `int` is arbitrary
precision, and standard tests (e.g. `2**100`, `10**30 - 1`, `(10**20)//3`, big `math.factorial`)
require exact arithmetic rather than `OverflowError`.

## Decision
- `Value` has both `Int(i64)` (fast path) and `Big(u32)` (arena index into `Vm.bigs`).
- `BigInt` is sign-magnitude with little-endian 32-bit limbs, canonicalised by `big_norm` (no
  leading zero limbs, zero has empty limbs and `neg = false`).
- All `i64` arithmetic uses checked operations (`add_checked`, `mul_checked`, `wrap_div`,
  `wrap_rem`); on overflow the operation promotes operands to `BigInt`, computes exactly, and
  normalises the result back to `Int` when it fits.
- Implemented operations: add/sub/mul, Python floor `divmod`, power, shifts (including arithmetic
  right shift for negatives), bitwise ops via two's-complement conversion, comparisons, decimal
  string conversion via base-10^9 chunk division, base 2/8/16 formatting, bit_length, bit_count,
  isqrt (Newton), factorial, modular pow and modular inverse.
- Float formatting uses `std.text.push_f64_shortest` with Python exponent formatting rules; float
  `repr`/`str` thresholds match CPython 3.9 (`>= 1e16` or `< 1e-4` use exponent form).
- Numeric tower follows Python: `bool` is an `int`, int/float comparisons and arithmetic promote to
  `f64`, `int` true division yields `float`, floor division and modulo follow Python sign rules.

## Consequences
- Exact Python integer semantics for the tested ranges; large arithmetic is slower than the i64
  fast path but correct.
- Complex numbers are not modelled; `(-1.0) ** 0.5` returns NaN instead of a complex value
  (documented gap).
