# Tier 2: printf-style %, str.format and f-strings.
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


# printf-style formatting.
check("pct_str", "%s" % "hi", "hi")
check("pct_int", "%d" % 42, "42")
check("pct_float", "%f" % 2.5, "2.500000")
check("pct_precision", "%.2f" % 3.14159, "3.14")
check("pct_precision_round", "%.0f" % 2.5, "2")
check("pct_width", "%5d" % 42, "   42")
check("pct_left_align", "%-5d|" % 42, "42   |")
check("pct_zero_pad", "%05d" % 42, "00042")
check("pct_plus", "%+d" % 7, "+7")
check("pct_negative_zero_pad", "%05d" % -7, "-0007")
check("pct_repr", "%r" % "hi", "'hi'")
check("pct_repr_list", "%r" % [1, 2], "[1, 2]")
check("pct_hex", "%x" % 255, "ff")
check("pct_hex_upper", "%X" % 255, "FF")
check("pct_oct", "%o" % 8, "10")
check("pct_char", "%c" % 65, "A")
check("pct_percent", "100%%" % (), "100%")
check("pct_tuple", "%s=%d" % ("x", 3), "x=3")
check("pct_map", "%(name)s:%(age)d" % {"name": "Ann", "age": 30}, "Ann:30")
check("pct_two_floats", "%.1f,%.2f" % (1.25, 2.345), "1.2,2.35")
check("pct_str_width", "%5s" % "ab", "   ab")
check("pct_str_precision", "%.2s" % "abcdef", "ab")
check("pct_int_as_str", "%d" % 1000000, "1000000")
check("pct_bool_as_int", "%d" % True, "1")
check("pct_scientific", "%e" % 1234.5, "1.234500e+03")

# str.format basics.
check("fmt_positional", "{} + {}".format(1, 2), "1 + 2")
check("fmt_repeated", "{0}-{0}".format("x"), "x-x")
check("fmt_reordered", "{1}{0}".format("a", "b"), "ba")
check("fmt_named", "{name} is {age}".format(name="Bob", age=7), "Bob is 7")
check("fmt_index_attr", "{0.real}".format(3), "3")
check("fmt_index_item", "{0[1]}".format(["a", "b"]), "b")
check("fmt_dict_key", "{d[k]}".format(d={"k": "v"}), "v")
check("fmt_brace_escape", "{{}}".format(), "{}")
check("fmt_align_left", "{:<5}".format("ab"), "ab   ")
check("fmt_align_right", "{:>5}".format("ab"), "   ab")
check("fmt_align_center", "{:^5}".format("ab"), " ab  ")
check("fmt_fill_center", "{:*^7}".format("hi"), "**hi***")
check("fmt_zero", "{:05d}".format(42), "00042")
check("fmt_sign", "{:+d}".format(42), "+42")
check("fmt_space_sign", "{: d}".format(42), " 42")
check("fmt_comma", "{:,}".format(1234567), "1,234,567")
check("fmt_underscore", "{:_}".format(1234567), "1_234_567")
check("fmt_float_precision", "{:.3f}".format(3.14159), "3.142")
check("fmt_float_default", "{}".format(1.5), "1.5")
check("fmt_float_width", "{:8.2f}".format(3.14159), "    3.14")
check("fmt_percent_spec", "{:.1%}".format(0.256), "25.6%")
check("fmt_binary", "{:b}".format(10), "1010")
check("fmt_hex", "{:x}".format(255), "ff")
check("fmt_hex_upper", "{:X}".format(255), "FF")
check("fmt_oct", "{:o}".format(9), "11")
check("fmt_bool_spec", "{:d}".format(True), "1")
check("fmt_conv_repr", "{!r}".format("hi"), "'hi'")
check("fmt_conv_str", "{!s}".format(None), "None")
check("fmt_nested_field", "{0:{width}}".format("x", width=5), "x    ")
check("fmt_number_alignment", "{:<6}".format(42), "42    ")

# f-strings.
value = 42
name = "World"
check("f_basic", f"hello {name}", "hello World")
check("f_expr", f"{value + 1}", "43")
check("f_expr_call", f"{name.upper()}", "WORLD")
check("f_repr", f"{name!r}", "'World'")
check("f_str_conv", f"{value!s}", "42")
check("f_format_spec", f"{value:05d}", "00042")
check("f_float", f"{3.14159:.2f}", "3.14")
check("f_width", f"{name:>10}", "     World")
check("f_alignment_left", f"{name:<8}|", "World   |")
check("f_center", f"{name:*^11}", "***World***")
check("f_nested_braces", f"{{{value}}}", "{42}")
check("f_dict", f"{ {'a': 1}['a'] }", "1")
check("f_list", f"{[1, 2, 3][1]}", "2")
check("f_conditional", f"{'yes' if value > 0 else 'no'}", "yes")
check("f_multiple", f"{value} {name} {value * 2}", "42 World 84")
check("f_equals_debug", f"{value=}", "value=42")
check("f_conversion_format", f"{3.14159!r:>10}", "   3.14159")
check("f_percent", f"{0.5:.0%}", "50%")
check("f_comma", f"{1234567:,}", "1,234,567")
check("f_tuple", f"{(1, 2)}", "(1, 2)")

# format() builtin.
check("builtin_format_int", format(42, "d"), "42")
check("builtin_format_pad", format(7, "04d"), "0007")
check("builtin_format_float", format(1.5, ".2f"), "1.50")
check("builtin_format_hex", format(255, "x"), "ff")
check("builtin_format_str", format("a", ">3"), "  a")
check("builtin_format_default", format(123), "123")

# Multi-line f-string expression and escaped literal braces.
check("fmt_mixed", "{} and {name}".format("first", name="second"), "first and second")
check("pct_long", "%-8s|%3d|%6.2f" % ("item", 5, 1.5), "item    |  5|  1.50")
print("SUMMARY passed=%d failed=%d" % (passed, failed))
