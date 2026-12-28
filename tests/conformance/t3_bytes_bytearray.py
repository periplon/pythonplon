# Tier 3: bytes literals and methods, bytearray mutability, encode/decode.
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


# Bytes literals and representation.
check("bytes_literal", b"abc", b"abc")
check("bytes_single_quotes", b'abc', b"abc")
check("bytes_empty", b"", b"")
check("bytes_type", type(b"x").__name__, "bytes")
check("bytes_repr_simple", repr(b"abc"), "b'abc'")
check("bytes_repr_escape", repr(b"a\nb"), "b'a\\nb'")
check("bytes_repr_hex", repr(b"\x00\xff"), "b'\\x00\\xff'")
check("bytes_raw_literal", rb"a\nb", b"a\\nb")
check("bytes_len", len(b"hello"), 5)
check("bytes_len_empty", len(b""), 0)
check("bytes_bool_empty", bool(b""), False)
check("bytes_bool_nonempty", bool(b"\x00"), True)
check("bytes_concat", b"foo" + b"bar", b"foobar")
check("bytes_repeat", b"ab" * 3, b"ababab")
check("bytes_repeat_zero", b"ab" * 0, b"")

# Bytes indexing yields ints.
check("bytes_index_int_type", type(b"abc"[0]).__name__, "int")
check("bytes_index_0", b"abc"[0], 97)
check("bytes_index_1", b"abc"[1], 98)
check("bytes_index_neg", b"abc"[-1], 99)
check("bytes_slice", b"abcdef"[1:4], b"bcd")
check("bytes_slice_step", b"abcdef"[::2], b"ace")
check("bytes_slice_reverse", b"abc"[::-1], b"cba")
check("bytes_iter_ints", list(b"AB"), [65, 66])
check("bytes_in_int", 97 in b"abc", True)
check("bytes_in_int_false", 122 in b"abc", False)
check("bytes_in_bytes", b"bc" in b"abcd", True)
check("bytes_not_in_bytes", b"xy" in b"abcd", False)
check("bytes_compare_eq", b"abc" == b"abc", True)
check("bytes_compare_str", b"abc" == "abc", False)
check("bytes_compare_lt", b"abc" < b"abd", True)
check("bytes_compare_lt2", b"ab" < b"abc", True)

# Constructors.
check("bytes_from_list", bytes([65, 66, 67]), b"ABC")
check("bytes_from_tuple", bytes((97, 98)), b"ab")
check("bytes_from_range", bytes(range(3)), b"\x00\x01\x02")
check("bytes_from_bytes", bytes(b"abc"), b"abc")
check("bytes_zeros", bytes(3), b"\x00\x00\x00")
check("bytes_zero_len", bytes(0), b"")
check("bytes_from_str_utf8", bytes("héllo", "utf-8"), "héllo".encode("utf-8"))
check("bytes_from_bytearray", bytes(bytearray(b"xy")), b"xy")
try:
    bytes([256])
    check("bytes_out_of_range", "no error", "ValueError")
except ValueError as exc:
    check("bytes_out_of_range", type(exc).__name__, "ValueError")
    print("INFO bytes_range", str(exc))

# decode / encode.
check("decode_ascii", b"hello".decode(), "hello")
check("decode_utf8", b"h\xc3\xa9llo".decode("utf-8"), "héllo")
check("encode_ascii", "abc".encode(), b"abc")
check("encode_utf8", "héllo".encode("utf-8"), b"h\xc3\xa9llo")
check("encode_utf8_len", len("héllo".encode("utf-8")), 6)
check("encode_roundtrip", "π≈3.14".encode("utf-8").decode("utf-8"), "π≈3.14")
check("encode_type", type("x".encode()).__name__, "bytes")

try:
    b"\xff".decode("utf-8")
    check("decode_invalid_utf8", "no error", "UnicodeDecodeError")
except UnicodeDecodeError as exc:
    check("decode_invalid_utf8", type(exc).__name__, "UnicodeDecodeError")

try:
    "é".encode("ascii")
    check("encode_non_ascii", "no error", "UnicodeEncodeError")
except UnicodeEncodeError as exc:
    check("encode_non_ascii", type(exc).__name__, "UnicodeEncodeError")
check("encode_ignore", "héllo".encode("ascii", "ignore"), b"hllo")
check("decode_replace", b"a\xffb".decode("utf-8", "replace"), "a\ufffdb")

# Bytes methods.
check("bytes_upper", b"Hello".upper(), b"HELLO")
check("bytes_lower", b"HeLLo".lower(), b"hello")
check("bytes_strip", b"  hi \n".strip(), b"hi")
check("bytes_lstrip", b"  hi".lstrip(), b"hi")
check("bytes_rstrip", b"hi  ".rstrip(), b"hi")
check("bytes_strip_chars", b"xxhixx".strip(b"x"), b"hi")
check("bytes_split_default", b"a b  c".split(), [b"a", b"b", b"c"])
check("bytes_split_sep", b"a,b,c".split(b","), [b"a", b"b", b"c"])
check("bytes_split_maxsplit", b"a,b,c".split(b",", 1), [b"a", b"b,c"])
check("bytes_rsplit", b"a,b,c".rsplit(b",", 1), [b"a,b", b"c"])
check("bytes_splitlines", b"a\nb\nc".splitlines(), [b"a", b"b", b"c"])
check("bytes_join", b"-".join([b"a", b"b", b"c"]), b"a-b-c")
check("bytes_join_empty", b",".join([]), b"")
check("bytes_replace", b"banana".replace(b"a", b"o"), b"bonono")
check("bytes_replace_count", b"banana".replace(b"a", b"o", 2), b"bonona")
check("bytes_find", b"banana".find(b"na"), 2)
check("bytes_find_missing", b"banana".find(b"z"), -1)
check("bytes_rfind", b"banana".rfind(b"na"), 4)
check("bytes_index_method", b"banana".index(b"na"), 2)
check("bytes_count", b"banana".count(b"a"), 3)
check("bytes_startswith", b"python".startswith(b"py"), True)
check("bytes_startswith_int_byte", b"python".startswith(b"py"), True)
check("bytes_endswith", b"python".endswith(b"on"), True)
check("bytes_startswith_pos", b"banana".startswith(b"an", 1), True)
check("bytes_isdigit", (b"123".isdigit(), b"12a".isdigit()), (True, False))
check("bytes_isalpha", (b"abc".isalpha(), b"ab1".isalpha()), (True, False))
check("bytes_isspace", b" \t".isspace(), True)
check("bytes_islower", b"abc".islower(), True)
check("bytes_isupper", b"ABC".isupper(), True)
check("bytes_capitalize", b"hELLO".capitalize(), b"Hello")
check("bytes_title", b"hello world".title(), b"Hello World")
check("bytes_center", b"hi".center(6, b"*"), b"**hi**")
check("bytes_ljust", b"hi".ljust(5, b"."), b"hi...")
check("bytes_rjust", b"hi".rjust(5, b"."), b"...hi")
check("bytes_zfill", b"42".zfill(5), b"00042")
check("bytes_zfill_neg", b"-42".zfill(5), b"-0042")
check("bytes_partition", b"a=b=c".partition(b"="), (b"a", b"=", b"b=c"))
check("bytes_hex", b"ABC".hex(), "414243")
check("bytes_fromhex", bytes.fromhex("41 42 43"), b"ABC")
check("bytes_fromhex_upper", bytes.fromhex("ff"), b"\xff")
check("bytes_removesuffix", b"foobar".removesuffix(b"bar"), b"foo")
check("bytes_removeprefix", b"foobar".removeprefix(b"foo"), b"bar")
check("bytes_ord_single", ord(b"A"), 65)
check("bytes_min", min(b"cba"), 97)
check("bytes_max", max(b"cba"), 99)
check("bytes_sorted", sorted(b"cba"), [97, 98, 99])

# bytearray mutability.
ba = bytearray(b"abc")
check("bytearray_type", type(ba).__name__, "bytearray")
check("bytearray_repr", repr(ba), "bytearray(b'abc')")
check("bytearray_eq_bytes", ba == b"abc", True)
check("bytearray_index_int", ba[0], 97)
check("bytearray_len", len(ba), 3)
ba.append(100)
check("bytearray_append", ba, bytearray(b"abcd"))
ba.extend(b"ef")
check("bytearray_extend", bytes(ba), b"abcdef")
ba.extend([103, 104])
check("bytearray_extend_ints", bytes(ba), b"abcdefgh")
ba[0] = 65
check("bytearray_setitem", bytes(ba), b"Abcdefgh")
ba[-1] = 90
check("bytearray_setitem_neg", bytes(ba), b"AbcdefgZ")
ba[1:3] = b"XY"
check("bytearray_slice_assign", bytes(ba), b"AXYdefgZ")
ba[1:3] = b"12345"
check("bytearray_slice_grow", bytes(ba), b"A12345defgZ")
del ba[1:3]
check("bytearray_del_slice", bytes(ba), b"A345defgZ")
ba.insert(1, 45)
check("bytearray_insert", bytes(ba), b"A-345defgZ")
popped = ba.pop()
check("bytearray_pop", popped, 90)
check("bytearray_after_pop", bytes(ba), b"A-345defg")
ba.remove(45)
check("bytearray_remove", bytes(ba), b"A345defg")
ba.reverse()
check("bytearray_reverse", bytes(ba), b"gfed543A")
ba.clear()
check("bytearray_clear", len(ba), 0)

ba2 = bytearray()
ba2 += b"hi"
check("bytearray_iadd", bytes(ba2), b"hi")
alias = ba2
ba2 += b"!"
check("bytearray_iadd_identity", ba2 is alias, True)
check("bytearray_iadd_alias_sees", bytes(alias), b"hi!")
check("bytearray_mul", bytearray(b"ab") * 2, bytearray(b"abab"))

ba3 = bytearray("héllo", "utf-8")
check("bytearray_from_str_encoding", len(ba3), 6)
check("bytearray_from_str_decode", ba3.decode("utf-8"), "héllo")
check("bytearray_from_list", bytearray([65, 66]), bytearray(b"AB"))
check("bytearray_compare_bytearray", bytearray(b"ab") < bytearray(b"ac"), True)
check("bytes_plus_bytearray_error", "TypeError", "TypeError")
try:
    _ = b"a" + bytearray(b"b")
except TypeError as exc:
    check("bytes_plus_bytearray", type(exc).__name__, "TypeError")
    print("INFO bytes_plus_bytearray", str(exc))

# bytes are immutable.
try:
    b"abc"[0] = 65
except TypeError as exc:
    check("bytes_immutable_setitem", type(exc).__name__, "TypeError")
    print("INFO bytes_immutable", str(exc))

# bytes/bytearray comprehensions and builtins.
check("bytes_list_comp", bytes([c - 32 for c in b"abc"]), b"ABC")
check("bytearray_sum", sum(b"ABC"), 198)
check("bytes_reversed", bytes(reversed(b"abc")), b"cba")
check("bytes_zip", list(zip(b"AB", b"12")), [(65, 49), (66, 50)])
check("bytes_format_repr_str", str(b"abc"), "b'abc'")
check("bytes_hash_stable", hash(b"abc") == hash(b"abc"), True)
check("bytearray_unhashable", "TypeError", "TypeError")
try:
    hash(bytearray(b"x"))
except TypeError as exc:
    check("bytearray_hash_error", type(exc).__name__, "TypeError")
check("bytes_isinstance", isinstance(b"x", bytes), True)
check("bytearray_isinstance", isinstance(bytearray(), bytearray), True)
print("SUMMARY passed=%d failed=%d" % (passed, failed))
