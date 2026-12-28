# Tier 2: multiple inheritance, cooperative super, MRO, classmethod, staticmethod.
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


def mro_names(cls):
    return [c.__name__ for c in cls.__mro__]


# Diamond cooperative inheritance.
class A:
    def who(self):
        return "A"

    def chain(self):
        return "A"


class B(A):
    def who(self):
        return "B"

    def chain(self):
        return "B>" + super().chain()


class C(A):
    def who(self):
        return "C"

    def chain(self):
        return "C>" + super().chain()


class D(B, C):
    def who(self):
        return "D"

    def chain(self):
        return "D>" + super().chain()


check("single_mro", mro_names(A), ["A", "object"])
check("diamond_mro", mro_names(D), ["D", "B", "C", "A", "object"])
check("diamond_who", D().who(), "D")
check("cooperative_chain", D().chain(), "D>B>C>A")
check("b_chain", B().chain(), "B>A")
check("c_chain", C().chain(), "C>A")
check("a_chain", A().chain(), "A")
check("diamond_instance_of_all", [isinstance(D(), k) for k in (D, B, C, A, object)], [True] * 5)
check("diamond_issubclass", issubclass(D, C), True)
check("mro_issubclass_b_c", issubclass(B, C), False)

# Reverse base order changes MRO.
class E(C, B):
    pass


check("reverse_mro", mro_names(E), ["E", "C", "B", "A", "object"])
check("reverse_chain", E().chain(), "C>B>A")

# __init__ chain via super() in multiple inheritance.
log = []


class Base1:
    def __init__(self, **kwargs):
        log.append("Base1")
        super().__init__(**kwargs)


class Mix1(Base1):
    def __init__(self, **kwargs):
        log.append("Mix1-before")
        super().__init__(**kwargs)
        log.append("Mix1-after")


class Mix2(Base1):
    def __init__(self, **kwargs):
        log.append("Mix2-before")
        super().__init__(**kwargs)
        log.append("Mix2-after")


class Combined(Mix1, Mix2):
    def __init__(self, **kwargs):
        log.append("Combined-before")
        super().__init__(**kwargs)
        log.append("Combined-after")


Combined()
check("cooperative_init_log", log,
      ["Combined-before", "Mix1-before", "Mix2-before", "Base1", "Mix2-after", "Mix1-after", "Combined-after"])

# super() with explicit class and instance.
class Parent:
    def greet(self):
        return "parent"


class Child(Parent):
    def greet(self):
        return "child+" + super().greet()

    def call_parent_direct(self):
        return super(Child, self).greet()


check("zero_arg_super", Child().greet(), "child+parent")
check("explicit_super", Child().call_parent_direct(), "parent")

# MRO conflict raises TypeError.
try:
    class BadMRO(A, D):
        pass
    check("mro_conflict", "created", "TypeError")
except TypeError as exc:
    check("mro_conflict", type(exc).__name__, "TypeError")
    print("INFO mro_conflict", str(exc))

# classmethod and staticmethod.
class Widget:
    count = 0
    label = "base"

    def __init__(self, name):
        self.name = name
        Widget.count += 1

    @classmethod
    def create(cls, name):
        return cls(name)

    @classmethod
    def describe_class(cls):
        return cls.__name__ + ":" + cls.label

    @classmethod
    def total(cls):
        return cls.count

    @staticmethod
    def add(a, b):
        return a + b

    def instance_name(self):
        return self.name


class FancyWidget(Widget):
    label = "fancy"

    @classmethod
    def create(cls, name):
        obj = super().create(name)
        obj.decorated = True
        return obj


w = Widget.create("plain")
check("classmethod_factory_type", type(w).__name__, "Widget")
check("classmethod_factory_name", w.name, "plain")
check("classmethod_cls_dispatch", type(FancyWidget.create("f")).__name__, "FancyWidget")
check("classmethod_inherited_attr", Widget.describe_class(), "Widget:base")
check("classmethod_override_attr", FancyWidget.describe_class(), "FancyWidget:fancy")
check("classmethod_counter", Widget.total(), 2)
fw = FancyWidget.create("f2")
check("classmethod_super_chain", fw.decorated, True)
check("classmethod_super_name", fw.name, "f2")
check("classmethod_counter_2", Widget.total(), 3)
check("staticmethod_call_class", Widget.add(2, 3), 5)
check("staticmethod_call_instance", w.add(4, 5), 9)
check("staticmethod_no_self", type(Widget.__dict__["add"]).__name__, "staticmethod")
check("classmethod_type", type(Widget.__dict__["create"]).__name__, "classmethod")
check("instance_not_bound_classmethod_result", Widget.total(), 3)

# Accessing classmethod through instance passes class, not instance.
check("classmethod_via_instance", w.describe_class(), "Widget:base")

# Base methods and overrides.
class Shape:
    def area(self):
        raise NotImplementedError("subclass must implement area")

    def describe(self):
        return "area=" + str(self.area())


class Square(Shape):
    def __init__(self, side):
        self.side = side

    def area(self):
        return self.side * self.side


class Rect(Shape):
    def __init__(self, w, h):
        self.w = w
        self.h = h

    def area(self):
        return self.w * self.h


try:
    Shape().area()
    check("not_implemented", "no error", "NotImplementedError")
except NotImplementedError as exc:
    check("not_implemented", type(exc).__name__, "NotImplementedError")
    print("INFO not_implemented", str(exc))

check("polymorphic_describe", [s.describe() for s in [Square(3), Rect(2, 5)]],
      ["area=9", "area=10"])
check("area_type", Shape.area.__name__, "area")

# Class attributes and __class__.
check("instance_class", w.__class__.__name__, "Widget")
check("type_is_class", type(w) is Widget, True)
check("subclass_class_attr_inherit", FancyWidget.count, 3)
check("set_class_attr_on_subclass_isolated", (setattr(FancyWidget, "count", 100), Widget.count)[1], 3)
check("subclass_attr_overridden", FancyWidget.count, 100)

# Mutable class attr shared.
class Shared:
    items = []


s1 = Shared()
s2 = Shared()
s1.items.append(1)
check("shared_class_list", s2.items, [1])
s1.items = [9]
check("assigned_instance_attr", s2.items, [1])
check("instance_attr_own", s1.items, [9])

# __new__ and __init__ ordering basics.
events = []


class Ordered:
    def __new__(cls, value):
        events.append("new:" + str(value))
        return super().__new__(cls)

    def __init__(self, value):
        events.append("init:" + str(value))
        self.value = value


ordered = Ordered(5)
check("new_init_events", events, ["new:5", "init:5"])
check("new_init_value", ordered.value, 5)
check("new_returns_instance", isinstance(ordered, Ordered), True)

# Abstract-like base with class-level dispatch table.
class Handler:
    registry = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if "name" in cls.__dict__:
            Handler.registry[cls.__dict__["name"]] = cls


class Alpha(Handler):
    name = "alpha"


class Beta(Handler):
    name = "beta"


check("init_subclass_registry", sorted(Handler.registry), ["alpha", "beta"])
check("init_subclass_dispatch", Handler.registry["beta"].__name__, "Beta")

# Calling a class returns new object with identity.
check("distinct_instances", Square(2) is Square(2), False)
check("class_bool", bool(Square), True)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
