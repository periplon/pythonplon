# Tier 3: metaclasses, dynamic class creation with type(), registration and __call__.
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


# type(name, bases, namespace) creates a class dynamically.
def dynamic_method(self):
    return self.x * 2


Dynamic = type("Dynamic", (object,), {"x": 5, "double": dynamic_method})
d = Dynamic()
check("type_class_name", Dynamic.__name__, "Dynamic")
check("type_class_attr", Dynamic.x, 5)
check("type_class_method", d.double(), 10)
check("type_class_instance", isinstance(d, Dynamic), True)
check("type_class_base", Dynamic.__bases__, (object,))
check("type_class_method_name", Dynamic.double.__name__, "dynamic_method")

# type() with inheritance.
class Base:
    def base_method(self):
        return "base"


Sub = type("Sub", (Base,), {"sub_method": lambda self: "sub"})
s = Sub()
check("type_with_base_method", s.base_method(), "base")
check("type_with_sub_method", s.sub_method(), "sub")
check("type_isinstance_base", isinstance(s, Base), True)

# Metaclass basics: __new__ and __init__ receive class creation info.
creation_log = []


class Meta(type):
    def __new__(mcls, name, bases, namespace):
        creation_log.append(("new", name, len(namespace)))
        cls = super().__new__(mcls, name, bases, dict(namespace))
        cls.created_by_meta = True
        return cls

    def __init__(cls, name, bases, namespace):
        creation_log.append(("init", name))
        super().__init__(name, bases, namespace)


class WithMeta(metaclass=Meta):
    a = 1
    b = 2


check("meta_created_attr", WithMeta.created_by_meta, True)
check("meta_type_is_meta", type(WithMeta) is Meta, True)
check("meta_instance_is_not_meta", isinstance(WithMeta(), Meta), False)
check("meta_log_new_first", creation_log[0][0], "new")
check("meta_log_new_name", creation_log[0][1], "WithMeta")
check("meta_log_init_second", creation_log[1], ("init", "WithMeta"))
check("meta_log_len", len(creation_log), 2)

# Metaclass attribute injection and validation via __new__.
class PluginMeta(type):
    def __new__(mcls, name, bases, namespace):
        namespace = dict(namespace)
        namespace["plugin_name"] = name.lower()
        if "run" in namespace and not callable(namespace["run"]):
            raise TypeError("run must be callable")
        return super().__new__(mcls, name, bases, namespace)


class MyPlugin(metaclass=PluginMeta):
    def run(self):
        return "running"


check("plugin_meta_injected", MyPlugin.plugin_name, "myplugin")
check("plugin_meta_run", MyPlugin().run(), "running")

try:
    class BadPlugin(metaclass=PluginMeta):
        run = 123
except TypeError as exc:
    check("plugin_meta_validation", type(exc).__name__, "TypeError")
    print("INFO plugin_meta_validation", str(exc))

# Class registry via metaclass.
registry = {}


class RegisterMeta(type):
    def __new__(mcls, name, bases, namespace):
        cls = super().__new__(mcls, name, bases, namespace)
        if bases:  # skip the base class itself
            registry[name] = cls
        return cls


class HandlerBase(metaclass=RegisterMeta):
    pass


class AlphaHandler(HandlerBase):
    pass


class BetaHandler(HandlerBase):
    pass


check("registry_keys", sorted(registry), ["AlphaHandler", "BetaHandler"])
check("registry_base_excluded", "HandlerBase" in registry, False)
check("registry_lookup", registry["BetaHandler"].__name__, "BetaHandler")
check("handler_meta_inherited", type(AlphaHandler) is RegisterMeta, True)
check("handler_instance_type", isinstance(AlphaHandler(), HandlerBase), True)

# Metaclass __call__ controls instantiation (singleton).
class SingletonMeta(type):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]


class Singleton(metaclass=SingletonMeta):
    def __init__(self):
        self.value = 42


s1 = Singleton()
s2 = Singleton()
check("singleton_identity", s1 is s2, True)
check("singleton_value", s1.value, 42)
s1.value = 99
check("singleton_shared_state", s2.value, 99)


class OtherSingleton(metaclass=SingletonMeta):
    pass


check("singleton_per_class", OtherSingleton() is not s1, True)


# Metaclass __call__ can intercept construction arguments.
class TrackingMeta(type):
    def __call__(cls, *args, **kwargs):
        calls.append((cls.__name__, args, sorted(kwargs.items())))
        return super().__call__(*args, **kwargs)


calls = []


class Tracked(metaclass=TrackingMeta):
    def __init__(self, x, y=0):
        self.x = x
        self.y = y


tr = Tracked(1, y=2)
check("meta_call_instance", (tr.x, tr.y), (1, 2))
check("meta_call_logged", calls, [("Tracked", (1,), [("y", 2)])])

# Dynamic class with metaclass via type().
def _dyn_meta_new(mcls, name, bases, ns):
    cls = type.__new__(mcls, name, bases, dict(ns))
    cls.tagged = True
    return cls


DynamicMeta = type("DynamicMeta", (type,), {
    "tag": "dyn-meta",
    "__new__": _dyn_meta_new,
})
check("dynamic_metaclass_created", isinstance(DynamicMeta, type), True)


class ViaDynamicMeta(metaclass=DynamicMeta):
    pass


check("dynamic_metaclass_attr", ViaDynamicMeta.tagged, True)
check("dynamic_metaclass_tag", ViaDynamicMeta.tag, "dyn-meta")

# __init_subclass__ hook is called for each subclass.
hooks = []


class HookBase:
    def __init_subclass__(cls, tag="default", **kwargs):
        super().__init_subclass__(**kwargs)
        hooks.append((cls.__name__, tag))


class HookA(HookBase):
    pass


class HookB(HookBase, tag="custom"):
    pass


check("init_subclass_hooks", hooks, [("HookA", "default"), ("HookB", "custom")])

# __set_name__ hook receives owner and descriptor name.
names = []


class NamedDescriptor:
    def __set_name__(self, owner, name):
        names.append((owner.__name__, name))


class UsesDescriptor:
    field = NamedDescriptor()
    other = NamedDescriptor()


check("set_name_hook", names, [("UsesDescriptor", "field"), ("UsesDescriptor", "other")])

# Class created with type() and metaclass conflict resolved (metaclass is most derived).
class MetaA(type):
    pass


class MetaB(MetaA):
    pass


class ClassWithMetaB(metaclass=MetaB):
    pass


Derived = type("Derived", (ClassWithMetaB,), {})
check("derived_metaclass", type(Derived) is MetaB, True)
check("derived_is_subclass", issubclass(Derived, ClassWithMetaB), True)
check("class_is_type_instance", isinstance(MetaB, type), True)

# type() of a class vs type() of an instance.
check("type_of_class", type(ClassWithMetaB).__name__, "MetaB")
check("type_of_instance", type(ClassWithMetaB()).__name__, "ClassWithMetaB")

# metaclass __getattr__ fallback on the class.
class MetaFallback(type):
    def __getattr__(cls, name):
        return "meta-missing:" + name


class FB(metaclass=MetaFallback):
    real = 1


check("meta_getattr_existing", FB.real, 1)
check("meta_getattr_fallback", FB.unknown_thing, "meta-missing:unknown_thing")

# Metaclass with __prepare__ custom namespace ordering.
class OrderedMeta(type):
    @classmethod
    def __prepare__(mcls, name, bases):
        return {}


class OrderedClass(metaclass=OrderedMeta):
    z = 1
    a = 2
    m = 3


check("prepare_attrs", (OrderedClass.z, OrderedClass.a, OrderedClass.m), (1, 2, 3))
check("prepare_meta", type(OrderedClass) is OrderedMeta, True)
check("prepare_metaclass_base", issubclass(OrderedMeta, type), True)

# Metaclass attributes inherited by instances? No: metaclass attrs visible on class.
check("meta_attr_class_access", hasattr(OrderedClass, "z"), True)
check("class_attr_visible_on_instance", OrderedClass().z, 1)

# Creating class with non-type method namespace and __slots__-less basics.
Slotted = type("Slotted", (), {"__init__": lambda self, v: setattr(self, "v", v)})
check("dynamic_init", Slotted(7).v, 7)
check("dynamic_callable", callable(Slotted), True)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
