# Tier 1: classes, instances, attributes, methods, inheritance and dunder basics.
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


class Point:
    """A 2D point."""

    kind = "point"

    def __init__(self, x, y):
        self.x = x
        self.y = y

    def norm_sq(self):
        return self.x * self.x + self.y * self.y

    def translate(self, dx, dy):
        self.x += dx
        self.y += dy
        return self

    def __str__(self):
        return "Point(%d, %d)" % (self.x, self.y)

    def __repr__(self):
        return "Point(x=%d, y=%d)" % (self.x, self.y)

    def __eq__(self, other):
        if not isinstance(other, Point):
            return NotImplemented
        return self.x == other.x and self.y == other.y


p = Point(3, 4)
check("attribute_x", p.x, 3)
check("attribute_y", p.y, 4)
check("method_call", p.norm_sq(), 25)
check("class_attr_via_instance", p.kind, "point")
check("class_attr_via_class", Point.kind, "point")
check("docstring", Point.__doc__, "A 2D point.")
check("str_dunder", str(p), "Point(3, 4)")
check("repr_dunder", repr(p), "Point(x=3, y=4)")
check("instance_type", type(p).__name__, "Point")
check("isinstance_point", isinstance(p, Point), True)
check("isinstance_object", isinstance(p, object), True)

p.translate(1, -1)
check("mutating_method_x", p.x, 4)
check("mutating_method_y", p.y, 3)
check("method_returns_self", p.translate(1, 1) is p, True)
check("chained_mutation", (p.x, p.y), (5, 4))

p2 = Point(5, 4)
check("eq_same", p == p2, True)
check("eq_other_type", p == "Point", False)
check("neq_same", p != p2, False)
check("neq_other", p != Point(1, 1), True)
class Plain:
    pass


check("default_identity_eq", Plain() == Plain(), False)
check("distinct_instances", Point(1, 1) is Point(1, 1), False)

# Instance attributes shadow class attributes.
class Counter:
    count = 0

    def __init__(self):
        Counter.count += 1
        self.id = Counter.count

    def bump(self):
        self.count += 1  # creates an instance attribute, does not mutate class
        return self.count


c1 = Counter()
c2 = Counter()
check("class_counter_1", c1.id, 1)
check("class_counter_2", c2.id, 2)
check("class_attr_unchanged_initially", Counter.count, 2)

check("bump_creates_instance_attr", c1.bump(), 3)
check("bump_second", c1.bump(), 4)
check("class_attr_still_two", Counter.count, 2)
check("other_instance_unaffected", c2.count, 2)
Counter.count = 100
check("class_attr_reassigned", c2.count, 100)
check("c1_own_attr_wins", c1.count, 4)


# Inheritance.
class Animal:
    def __init__(self, name):
        self.name = name

    def speak(self):
        return "..."

    def describe(self):
        return self.name + " says " + self.speak()


class Dog(Animal):
    def speak(self):
        return "woof"

    def fetch(self):
        return self.name + " fetches"


class Cat(Animal):
    def __init__(self, name, lives=9):
        super().__init__(name)
        self.lives = lives

    def speak(self):
        return "meow"


class Puppy(Dog):
    def speak(self):
        return "yip"

    def parent_speak(self):
        return super().speak()


d = Dog("Rex")
check("subclass_inherited_init", d.name, "Rex")
check("subclass_override", d.speak(), "woof")
check("inherited_method_uses_override", d.describe(), "Rex says woof")
check("subclass_new_method", d.fetch(), "Rex fetches")
check("dog_is_animal", isinstance(d, Animal), True)
check("dog_is_dog", isinstance(d, Dog), True)
check("animal_not_dog", isinstance(Animal("x"), Dog), False)
check("dog_superclass", Dog.__bases__, (Animal,))

cat = Cat("Mittens")
check("cat_default_arg", cat.lives, 9)
check("cat_custom_lives", Cat("Tom", 3).lives, 3)
check("cat_speak", cat.speak(), "meow")
check("cat_describe", cat.describe(), "Mittens says meow")
check("animal_speak", Animal("Generic").speak(), "...")

pup = Puppy("Tiny")
check("multilevel_inheritance", pup.speak(), "yip")
check("multilevel_super", pup.parent_speak(), "woof")
check("multilevel_describe", pup.describe(), "Tiny says yip")
check("multilevel_isinstance_base", isinstance(pup, Animal), True)

# Polymorphism through a list.
animals = [Dog("A"), Cat("B"), Puppy("C")]
check("polymorphic_calls", [a.speak() for a in animals], ["woof", "meow", "yip"])
check("polymorphic_describe", [a.describe() for a in animals],
      ["A says woof", "B says meow", "C says yip"])

# Explicit base class call.
class Base:
    def value(self):
        return 1


class Child(Base):
    def value(self):
        return Base.value(self) + 10


check("explicit_base_call", Child().value(), 11)

# __init__ returning non-None raises TypeError.
class BadInit:
    def __init__(self):
        return 5


try:
    BadInit()
except TypeError as exc:
    check("init_non_none_type", type(exc).__name__, "TypeError")
    print("INFO init_non_none", str(exc))

# Calling methods unbound via class.
check("unbound_call", Point.norm_sq(p), 41)
check("class_call_new_instance", type(Point(1, 2)).__name__, "Point")


# Attribute added dynamically.
class Bag:
    pass


bag = Bag()
bag.items = [1, 2]
bag.items.append(3)
check("dynamic_attr", bag.items, [1, 2, 3])
try:
    _ = bag.missing
except AttributeError as exc:
    check("missing_attr_type", type(exc).__name__, "AttributeError")
    print("INFO missing_attr", str(exc))


# Static-style class methods defined without decorators still work when called on class if they take explicit args.
class Math:
    def add(a, b):
        return a + b


check("plain_func_on_class", Math.add(2, 3), 5)

# Multiple simple subclass hierarchy and type checks.
check("issubclass_puppy", issubclass(Puppy, Animal), True)
check("issubclass_reverse", issubclass(Animal, Puppy), False)
check("class_type", type(Dog).__name__, "type")
check("object_base_missing", Dog.__bases__ == (Animal,), True)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
