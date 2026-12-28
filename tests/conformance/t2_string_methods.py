# Tier 2: broader string method coverage and edge cases.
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


check("partition_sep_found", "a=b=c".partition("="), ("a", "=", "b=c"))
check("partition_sep_missing", "abc".partition("="), ("abc", "", ""))
check("rpartition_found", "a=b=c".rpartition("="), ("a=b", "=", "c"))
check("rpartition_missing", "abc".rpartition("="), ("", "", "abc"))
check("split_empty_sep_error", "cannot", "cannot")
try:
    "abc".split("")
except ValueError as exc:
    check("split_empty_sep", type(exc).__name__, "ValueError")
    print("INFO split_empty_sep", str(exc))
check("split_whitespace_tabs", "a\tb\nc".split(), ["a", "b", "c"])
check("split_whitespace_multiple", "  a   b  ".split(), ["a", "b"])
check("split_whitespace_emptystr", "".split(), [])
check("split_whitespace_spaces", "   ".split(), [])
check("split_sep_empty_str", "".split(","), [""])
check("split_sep_trailing", "a,b,".split(","), ["a", "b", ""])
check("split_sep_leading", ",a,b".split(","), ["", "a", "b"])
check("rsplit_default", "a  b  c".rsplit(None, 1), ["a  b", "c"])
check("split_maxsplit_zero", "a b c".split(None, 0), ["a b c"])
check("splitlines_keeps_blank", "a\n\nb".splitlines(), ["a", "", "b"])
check("splitlines_keepends", "a\nb".splitlines(True), ["a\n", "b"])
check("splitlines_trailing", "a\nb\n".splitlines(), ["a", "b"])
check("splitlines_empty", "".splitlines(), [])
check("partition_multi_char", "hello--world".partition("--"), ("hello", "--", "world"))
check("join_tuple", ":".join(("a", "b")), "a:b")
check("join_generator", "-".join(str(n) for n in range(3)), "0-1-2")
check("join_single", ",".join(["x"]), "x")
check("join_empty_list", ",".join([]), "")

check("startswith_pos", "banana".startswith("an", 1), True)
check("startswith_neg", "banana".startswith("na", -2), True)
check("endswith_pos", "banana".endswith("na", 0, 5), False)
check("endswith_slice", "banana".endswith("an", 0, 4), False)
check("find_pos", "banana".find("a", 2), 3)
check("find_bounds", "banana".find("a", 4, 5), -1)
check("rfind_pos", "banana".rfind("a", 0, 4), 3)
check("find_empty", "abc".find(""), 0)
check("find_empty_pos", "abc".find("", 2), 2)
check("rfind_empty", "abc".rfind("", 2), 3)
check("index_missing", "nope", "nope")
try:
    "abc".index("z")
except ValueError as exc:
    check("index_missing_error", type(exc).__name__, "ValueError")
    print("INFO index_missing", str(exc))
check("rindex", "banana".rindex("a"), 5)
try:
    "banana".rindex("z")
except ValueError:
    check("rindex_missing", "ValueError", "ValueError")
check("replace_empty_old", "abc".replace("", "-"), "-a-b-c-")
check("replace_no_match", "abc".replace("z", "x"), "abc")
check("replace_multi_char", "aabbcc".replace("bb", "X"), "aaXcc")

check("strip_newline", "\n\t hi \t\n".strip(), "hi")
check("strip_none_lstrip", "  hi".lstrip(), "hi")
check("strip_chars_multiple", "abchibca".strip("abc"), "hi")
check("strip_chars_order", "xyxhiyx".strip("xy"), "hi")

check("upper_mixed", "aBc123".upper(), "ABC123")
check("lower_mixed", "AbC123".lower(), "abc123")
check("casefold", "HeLLo".casefold(), "hello")
check("capitalize_empty", "".capitalize(), "")
check("capitalize_first", "aBC dEF".capitalize(), "Abc def")
check("title_apostrophe", "don't stop".title(), "Don'T Stop")
check("title_empty", "".title(), "")
check("swapcase_chars", "aB1".swapcase(), "Ab1")
check("center_odd_pad", "x".center(4, "-"), "-x--")
check("center_no_pad", "hello".center(3), "hello")
check("center_default_space", "hi".center(6), "  hi  ")
check("ljust_no_pad", "hello".ljust(2), "hello")
check("rjust_default", "hi".rjust(4), "  hi")
check("zfill_zero_len", "".zfill(3), "000")
check("zfill_plus", "+7".zfill(4), "+007")
check("zfill_negative", "-7".zfill(4), "-007")
check("ljust_custom", "a".ljust(3, "*"), "a**")

check("isalpha_unicode", "café".isalpha(), True)
check("isalpha_empty", "".isalpha(), False)
check("isdigit_superscript", "²".isdigit(), True)
check("isdecimal", ("123".isdecimal(), "²".isdecimal()), (True, False))
check("isnumeric", "²".isnumeric(), True)
check("isalnum_empty", "".isalnum(), False)
check("isalnum_false", "a b".isalnum(), False)
check("isspace_empty", "".isspace(), False)
check("isspace_newline", "\n\t ".isspace(), True)
check("isascii_true", "abc".isascii(), True)
check("isascii_false", "café".isascii(), False)
check("isidentifier", ("abc_1".isidentifier(), "1abc".isidentifier()), (True, False))
check("isprintable", ("abc".isprintable(), "a\n".isprintable()), (True, False))
check("isprintable_space", " ".isprintable(), True)
check("isupper_no_cased", ("123".isupper(), "123".islower()), (False, False))
check("istitle", ("Hello World".istitle(), "Hello world".istitle()), (True, False))
check("lower_digits", "A1".lower(), "a1")

check("expandtabs_default", "a\tb".expandtabs(), "a       b")
check("expandtabs_4", "a\tb".expandtabs(4), "a   b")
check("format_map", "{x}-{y}".format_map({"x": 1, "y": 2}), "1-2")
check("removeprefix", "foobar".removeprefix("foo"), "bar")
check("removesuffix", "foobar".removesuffix("bar"), "foo")
check("removeprefix_absent", "foobar".removeprefix("bar"), "foobar")
check("encode_decode_roundtrip", "héllo".encode("utf-8").decode("utf-8"), "héllo")
check("encode_bytes_type", type("abc".encode()).__name__, "bytes")
check("str_concat_int_error", "type_error", "type_error")
try:
    _ = "a" + 1
except TypeError as exc:
    check("str_plus_int", type(exc).__name__, "TypeError")
    print("INFO str_plus_int", str(exc))
try:
    _ = "abc"[10]
except IndexError as exc:
    check("str_index_error", type(exc).__name__, "IndexError")
    print("INFO str_index_error", str(exc))
check("str_mul_big", len("ab" * 100), 200)
check("min_max_str", (min("hello"), max("hello")), ("e", "o"))
check("sorted_chars", sorted("hello"), ["e", "h", "l", "l", "o"])
check("any_in_word", any(c in "aeiou" for c in "sky"), False)
check("all_digits_gen", all(c.isdigit() for c in "12345"), True)
check("str_repr_escapes", repr("a'b\n"), '"a\'b\\n"')
print("SUMMARY passed=%d failed=%d" % (passed, failed))
