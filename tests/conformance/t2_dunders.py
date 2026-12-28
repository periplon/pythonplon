# Tier 2: operator overloading and special methods on user classes.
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


class Vec:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __repr__(self):
        return "Vec(%d, %d)" % (self.x, self.y)

    def __str__(self):
        return "(%d,%d)" % (self.x, self.y)

    def __add__(self, other):
        if isinstance(other, Vec):
            return Vec(self.x + other.x, self.y + other.y)
        return NotImplemented

    def __sub__(self, other):
        return Vec(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar):
        return Vec(self.x * scalar, self.y * scalar)

    def __rmul__(self, scalar):
        return Vec(self.x * scalar, self.y * scalar)

    def __neg__(self):
        return Vec(-self.x, -self.y)

    def __pos__(self):
        return Vec(self.x, self.y)

    def __abs__(self):
        return (self.x * self.x + self.y * self.y) ** 0.5

    def __eq__(self, other):
        if not isinstance(other, Vec):
            return NotImplemented
        return (self.x, self.y) == (other.x, other.y)

    def __ne__(self, other):
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    def __lt__(self, other):
        return (self.x, self.y) < (other.x, other.y)

    def __le__(self, other):
        return (self.x, self.y) <= (other.x, other.y)

    def __gt__(self, other):
        return (self.x, self.y) > (other.x, other.y)

    def __ge__(self, other):
        return (self.x, self.y) >= (other.x, other.y)

    def __bool__(self):
        return not (self.x == 0 and self.y == 0)

    def __len__(self):
        return 2

    def __getitem__(self, index):
        if index in (0, -2):
            return self.x
        if index in (1, -1):
            return self.y
        raise IndexError("Vec index out of range")

    def __setitem__(self, index, value):
        if index in (0, -2):
            self.x = value
        elif index in (1, -1):
            self.y = value
        else:
            raise IndexError("Vec index out of range")

    def __contains__(self, value):
        return value in (self.x, self.y)

    def __call__(self, scale):
        return Vec(self.x * scale, self.y * scale)

    def __hash__(self):
        return hash((self.x, self.y))

    def __int__(self):
        return self.x


a = Vec(1, 2)
b = Vec(3, 4)
check("repr", repr(a), "Vec(1, 2)")
check("str", str(a), "(1,2)")
check("add", a + b, Vec(4, 6))
check("add_repr", repr(a + b), "Vec(4, 6)")
check("sub", b - a, Vec(2, 2))
check("mul_right", a * 3, Vec(3, 6))
check("mul_left_rmul", 3 * a, Vec(3, 6))
check("neg", -a, Vec(-1, -2))
check("pos", +a, Vec(1, 2))
check("abs", abs(Vec(3, 4)), 5.0)
check("eq_true", Vec(1, 2) == Vec(1, 2), True)
check("eq_false", a == b, False)
check("eq_other_type", a == (1, 2), False)
check("ne_true", a != b, True)
check("ne_false", a != Vec(1, 2), False)
check("lt", a < b, True)
check("le_equal", a <= Vec(1, 2), True)
check("gt", b > a, True)
check("ge_equal", a >= Vec(1, 2), True)
check("sort_with_lt", sorted([Vec(2, 1), Vec(1, 5), Vec(1, 2)]),
      [Vec(1, 2), Vec(1, 5), Vec(2, 1)])
check("bool_nonzero", bool(a), True)
check("bool_zero", bool(Vec(0, 0)), False)
check("if_truthiness", "yes" if a else "no", "yes")
check("len_dunder", len(a), 2)
check("getitem_0", a[0], 1)
check("getitem_1", a[1], 2)
check("getitem_neg", a[-1], 2)
try:
    _ = a[5]
except IndexError as exc:
    check("getitem_out_of_range", type(exc).__name__, "IndexError")
    print("INFO getitem_error", str(exc))
mutable = Vec(5, 6)
mutable[0] = 50
mutable[-1] = 60
check("setitem", (mutable.x, mutable.y), (50, 60))
check("contains_x", 50 in mutable, True)
check("contains_y", 60 in mutable, True)
check("contains_missing", 7 in mutable, False)
check("call_dunder", a(10), Vec(10, 20))
check("call_dunder_repr", repr(a(2)), "Vec(2, 4)")
check("hash_usable_as_key", {Vec(1, 2): "found"}[Vec(1, 2)], "found")
check("int_dunder", int(Vec(7, 8)), 7)

# NotImplemented falls back to reflected / type error.
try:
    _ = a + 1
except TypeError as exc:
    check("add_unsupported", type(exc).__name__, "TypeError")
    print("INFO add_unsupported", str(exc))

# __radd__ on custom class.
class Reflected:
    def __init__(self, v):
        self.v = v

    def __repr__(self):
        return "Reflected(%d)" % self.v

    def __radd__(self, other):
        return Reflected(other + self.v)


check("radd", repr(10 + Reflected(5)), "Reflected(15)")

# __iadd__ in-place operator.
class Accum:
    def __init__(self, items):
        self.items = list(items)

    def __iadd__(self, other):
        self.items.extend(other)
        return self

    def __repr__(self):
        return "Accum(%r)" % (self.items,)


acc = Accum([1, 2])
acc_alias = acc
acc += [3]
check("iadd_dunder", repr(acc), "Accum([1, 2, 3])")
check("iadd_dunder_identity", acc is acc_alias, True)

# Custom iterable and iterator.
class Range3:
    def __init__(self, n):
        self.n = n

    def __iter__(self):
        return Iter3(self.n)


class Iter3:
    def __init__(self, n):
        self.i = 0
        self.n = n

    def __iter__(self):
        return self

    def __next__(self):
        if self.i >= self.n:
            raise StopIteration
        value = self.i
        self.i += 1
        return value


check("custom_iter_list", list(Range3(4)), [0, 1, 2, 3])
check("custom_iter_sum", sum(Range3(5)), 10)
check("custom_iter_loop", [x * 2 for x in Range3(3)], [0, 2, 4])
it = iter(Range3(2))
check("custom_next_0", next(it), 0)
check("custom_next_1", next(it), 1)
try:
    next(it)
except StopIteration:
    check("custom_next_stop", "StopIteration", "StopIteration")

# __getattr__ fallback and __setattr__/__getattribute__ basics.
class Fallback:
    def __init__(self):
        self.real = 1

    def __getattr__(self, name):
        return "missing:" + name


fb = Fallback()
check("normal_attr", fb.real, 1)
check("getattr_fallback", fb.whatever, "missing:whatever")


class Container:
    def __init__(self):
        self._data = {}

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        self._data[key] = value

    def __delitem__(self, key):
        del self._data[key]


cont = Container()
cont["a"] = 1
cont["b"] = 2
check("container_getitem", cont["a"], 1)
del cont["a"]
check("container_delitem", "a" in cont._data, False)
check("container_keys", sorted(cont._data), ["b"])
print("SUMMARY passed=%d failed=%d" % (passed, failed))
