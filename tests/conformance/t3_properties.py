# Tier 3: properties, setters/deleters, read-only properties, descriptors, __set_name__.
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


class Temperature:
    def __init__(self, celsius):
        self.celsius = celsius

    @property
    def celsius(self):
        return self._celsius

    @celsius.setter
    def celsius(self, value):
        if value < -273.15:
            raise ValueError("temperature below absolute zero")
        self._celsius = value

    @celsius.deleter
    def celsius(self):
        self._celsius = 0

    @property
    def fahrenheit(self):
        return self._celsius * 9 / 5 + 32

    @fahrenheit.setter
    def fahrenheit(self, value):
        self.celsius = (value - 32) * 5 / 9


t = Temperature(100)
check("property_get", t.celsius, 100)
check("property_computed", t.fahrenheit, 212.0)
t.celsius = 0
check("property_set", t.celsius, 0)
check("property_after_set", t.celsius, 0)
t.celsius = 25
check("setter_called", t.celsius, 25)
check("setter_computed", t.fahrenheit, 77.0)
t.fahrenheit = 212
check("computed_setter", t.celsius, 100)
try:
    t.celsius = -300
except ValueError as exc:
    check("setter_validation", type(exc).__name__, "ValueError")
    check("setter_validation_msg", str(exc), "temperature below absolute zero")
check("setter_validation_keeps_old", t.celsius, 100)
del t.celsius
check("deleter", t.celsius, 0)
t.celsius = 10
check("after_delete_reassign", t.celsius, 10)
check("property_obj_type", type(Temperature.celsius).__name__, "property")
check("property_fget_attr", Temperature.celsius.fget(t), 10)

# Read-only property.
class Circle:
    def __init__(self, radius):
        self._radius = radius

    @property
    def radius(self):
        return self._radius

    @property
    def area(self):
        return 3.14 * self._radius * self._radius


c = Circle(2)
check("readonly_get", c.radius, 2)
check("readonly_computed", c.area, 12.56)
try:
    c.area = 5
except AttributeError as exc:
    check("readonly_set_attrerror", type(exc).__name__, "AttributeError")
    print("INFO readonly_set", str(exc))
try:
    del c.area
except AttributeError:
    check("readonly_del_attrerror", "AttributeError", "AttributeError")

# Property inheritance override.
class Base:
    def __init__(self, value):
        self._value = value

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, new):
        self._value = new * 2


class Child(Base):
    @property
    def value(self):
        return self._value + 1

    @value.setter
    def value(self, new):
        self._value = new * 10


b = Base(5)
ch = Child(5)
check("base_get", b.value, 5)
b.value = 5
check("base_set", b.value, 10)
check("child_get_override", ch.value, 6)
ch.value = 3
check("child_set_override", ch.value, 31)
b.value = 3
check("base_set_unchanged", b.value, 6)

# Property using helper methods and caching.
class Lazy:
    def __init__(self):
        self.computations = 0

    @property
    def expensive(self):
        self.computations += 1
        return 42


lazy = Lazy()
check("lazy_first", lazy.expensive, 42)
check("lazy_first_count", lazy.computations, 1)
check("lazy_second", lazy.expensive, 42)
check("lazy_recomputed", lazy.computations, 2)


class Cached:
    def __init__(self):
        self._cache = None

    @property
    def value(self):
        if self._cache is None:
            self._cache = "computed"
        return self._cache


cached = Cached()
check("cached_first", cached.value, "computed")
check("cached_returns_same", cached.value, "computed")

# Property with docstring.
class Documented:
    @property
    def name(self):
        """The name."""
        return "doc"


check("property_docstring", Documented.name.__doc__, "The name.")

# Custom data descriptor with __set_name__ and validation.
class Positive:
    def __set_name__(self, owner, name):
        self.attr = "_" + name

    def __get__(self, instance, owner=None):
        if instance is None:
            return self
        return getattr(instance, self.attr, 0)

    def __set__(self, instance, value):
        if value < 0:
            raise ValueError("must be non-negative")
        setattr(instance, self.attr, value)


class Product:
    price = Positive()
    quantity = Positive()

    def __init__(self, price, quantity):
        self.price = price
        self.quantity = quantity

    @property
    def total(self):
        return self.price * self.quantity


p = Product(10, 3)
check("descriptor_set_name_price", p._price, 10)
check("descriptor_set_name_quantity", p._quantity, 3)
check("descriptor_get", p.price, 10)
check("descriptor_property_total", p.total, 30)
p.price = 20
check("descriptor_update", p.total, 60)
try:
    p.quantity = -1
except ValueError as exc:
    check("descriptor_validation", str(exc), "must be non-negative")
check("descriptor_validation_keeps", p.quantity, 3)
check("descriptor_class_access", type(Product.price).__name__, "Positive")
check("descriptor_class_access_identity", Product.price is Product.__dict__["price"], True)

# Non-data descriptor: instance __dict__ takes precedence.
class NonData:
    def __get__(self, instance, owner=None):
        return "from-descriptor"


class WithNonData:
    attr = NonData()


nd = WithNonData()
check("nondata_descriptor_get", nd.attr, "from-descriptor")
nd.attr = "instance-value"
check("nondata_instance_wins", nd.attr, "instance-value")
del nd.attr
check("nondata_after_delete", nd.attr, "from-descriptor")

# Property combined with classmethod/staticmethod and inheritance.
class Config:
    _default = "base"

    @property
    def mode(self):
        return self._mode

    @mode.setter
    def mode(self, value):
        self._mode = value.upper()

    @classmethod
    def create(cls, mode):
        obj = cls()
        obj.mode = mode
        return obj

    @staticmethod
    def normalize(text):
        return text.strip().lower()


cfg = Config.create(" test ")
check("property_via_classmethod", cfg.mode, " TEST ")
check("staticmethod_companion", Config.normalize("  Test "), "test")

# Property accessed through class returns property object, not value.
check("property_class_attr", isinstance(Config.mode, property), True)
check("property_fget_call", (lambda prop, obj: prop.fget(obj))(Config.mode, cfg), " TEST ")
check("property_fset_exists", Config.mode.fset is not None, True)

# Setting arbitrary attribute on object with property is still allowed.
cfg.extra = 5
check("extra_instance_attr", cfg.extra, 5)

# Property with dynamic attribute name via object.__setattr__.
class Strict:
    def __init__(self):
        object.__setattr__(self, "fixed", 1)


st = Strict()
check("object_setattr_direct", st.fixed, 1)

# Descriptor on class used for computed length-like access.
class Counted:
    def __init__(self):
        self.entries = []

    @property
    def count(self):
        return len(self.entries)

    def add(self, item):
        self.entries.append(item)


cc = Counted()
check("computed_count_empty", cc.count, 0)
cc.add("x")
cc.add("y")
check("computed_count_two", cc.count, 2)
cc.entries.clear()
check("computed_count_clear", cc.count, 0)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
