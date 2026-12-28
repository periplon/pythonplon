import os, io, re

def check(label, got, want):
    if got == want:
        print("PASS", label, repr(got))
    else:
        print("FAIL", label, repr(got), "!=", repr(want))

# os.path
check("join1", os.path.join("a", "b", "c"), "a/b/c")
check("join2", os.path.join("/a", "b", "/c", "d"), "/c/d")
check("join3", os.path.join("a/", "b"), "a/b")
check("join4", os.path.join("a", ""), "a/")
check("split1", os.path.split("/a/b/c"), ("/a/b", "c"))
check("split2", os.path.split("a"), ("", "a"))
check("split3", os.path.split("/"), ("/", ""))
check("split4", os.path.split("a/"), ("a", ""))
check("splitext1", os.path.splitext("a/b.tar.gz"), ("a/b.tar", ".gz"))
check("splitext2", os.path.splitext(".bashrc"), (".bashrc", ""))
check("splitext3", os.path.splitext("a."), ("a", "."))
check("dirname1", os.path.dirname("/a/b/c"), "/a/b")
check("basename1", os.path.basename("/a/b/c"), "c")
check("normpath1", os.path.normpath("a/./b/../c/"), "a/c")
check("normpath2", os.path.normpath("/a//b/.."), "/a")
check("normpath3", os.path.normpath(""), ".")
check("normpath4", os.path.normpath("a/../../b"), "../b")
check("isabs", (os.path.isabs("/x"), os.path.isabs("x")), (True, False))
check("commonprefix", os.path.commonprefix(["/usr/lib", "/usr/local/lib"]), "/usr/l")
check("commonpath", os.path.commonpath(["/usr/lib", "/usr/local/lib"]), "/usr")
check("relpath", os.path.relpath("/a/b/c", "/a/d"), "../b/c")
old_home = os.environ.get("HOME")
os.environ["HOME"] = "/fake_home"
check("expanduser", os.path.expanduser("~/x"), "/fake_home/x")
if old_home is None:
    del os.environ["HOME"]
else:
    os.environ["HOME"] = old_home
check("sep", (os.sep, os.pathsep, os.curdir, os.pardir, os.devnull), ("/", ":", ".", "..", "/dev/null"))
check("name", os.name, "posix")
check("fsencode", os.fsencode("abc"), b"abc")
check("fsdecode", os.fsdecode(b"abc"), "abc")

# io StringIO / BytesIO
s = io.StringIO("hello\nworld\n")
check("sio_type", isinstance(s, io.TextIOBase), True)
check("sio_read", s.read(), "hello\nworld\n")
check("sio_tell_end", s.tell(), 12)
check("sio_seek0", s.seek(0), 0)
check("sio_line1", s.readline(), "hello\n")
check("sio_line2", s.readline(), "world\n")
check("sio_line3", s.readline(), "")
s2 = io.StringIO()
check("sio_write", (s2.write("abc"), s2.write("def")), (3, 3))
check("sio_val", s2.getvalue(), "abcdef")
s2.seek(2)
s2.write("XY")
check("sio_overwrite", s2.getvalue(), "abXYef")
check("sio_trunc", s2.truncate(4), 4)
check("sio_trunc_val", s2.getvalue(), "abXY")
check("sio_lines", list(io.StringIO("a\nb\n")), ["a\n", "b\n"])

b = io.BytesIO(b"abcdef")
check("bio_type", isinstance(b, io.BufferedIOBase), True)
check("bio_read", b.read(3), b"abc")
check("bio_tell", b.tell(), 3)
check("bio_write", b.write(b"XY"), 2)
check("bio_val", b.getvalue(), b"abcXYf")
b.seek(0)
check("bio_readline", b.readline(), b"abcXYf")
check("bio_iter", list(io.BytesIO(b"x\ny\n")), [b"x\n", b"y\n"])

# TextIOWrapper over BytesIO
tw = io.TextIOWrapper(io.BytesIO(b"one\ntwo\n"), encoding="utf-8")
check("tw_read", tw.read(), "one\ntwo\n")
tw2 = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
check("tw_write", tw2.write("hello\n"), 6)
tw2.flush()
check("tw_buf", tw2.buffer.getvalue(), b"hello\n")
check("tw_encoding", tw2.encoding, "utf-8")

# open, os filesystem virtual
base = "/tmp/pp_io_conf_42"
try:
    os.mkdir(base)
except FileExistsError:
    pass
p = os.path.join(base, "a.txt")
with open(p, "w") as f:
    check("file_write", f.write("line1\nline2"), 11)
    check("file_closed_in", f.closed, False)
check("file_closed_after", f.closed, True)
check("exists", (os.path.exists(p), os.path.isfile(p), os.path.isdir(base)), (True, True, True))
check("size", os.path.getsize(p), 11)
with open(p, "r") as f:
    check("file_read", f.read(), "line1\nline2")
with open(p, "a") as f:
    f.write("\nline3")
with open(p, "r") as f:
    check("file_lines", f.readlines(), ["line1\n", "line2\n", "line3"])
with open(p, "rb") as f:
    check("file_bin", f.read(), b"line1\nline2\nline3")
with open(p, "r+") as f:
    f.seek(0)
    f.write("LINE")
    f.seek(0)
    check("file_rplus", f.read(4), "LINE")
with open(p, "rb") as f:
    f.seek(2)
    check("file_seek", f.read(3), b"NE1")
check("listdir", sorted(os.listdir(base)), ["a.txt"])
q = os.path.join(base, "b.txt")
os.rename(p, q)
check("rename", (os.path.exists(p), os.path.exists(q)), (False, True))
os.remove(q)
check("remove", os.path.exists(q), False)
os.rmdir(base)
check("rmdir", os.path.isdir(base), False)

# errors
try:
    open("/tmp/pp_no_such_dir_zz/file.txt")
    check("filenotfound", "no error", "FileNotFoundError")
except FileNotFoundError:
    check("filenotfound", "FileNotFoundError", "FileNotFoundError")
try:
    os.mkdir("/tmp")
    check("fileexists", "no error", "FileExistsError")
except FileExistsError:
    check("fileexists", "FileExistsError", "FileExistsError")

# os.environ
os.environ["PP_CONF_VAR"] = "value"
check("env_get", os.environ["PP_CONF_VAR"], "value")
check("env_getenv", os.getenv("PP_CONF_VAR"), "value")
check("env_default", os.getenv("PP_MISSING_ZZ", "d"), "d")
del os.environ["PP_CONF_VAR"]
check("env_deleted", "PP_CONF_VAR" in os.environ, False)

# re
check("re_match", re.match(r"(\d+)-(\w+)", "123-abc").groups(), ("123", "abc"))
check("re_search", re.search(r"b+", "abbbc").group(0), "bbb")
check("re_findall", re.findall(r"\d+", "a12b345c6"), ["12", "345", "6"])
check("re_sub", re.sub(r"(\w+)@(\w+)", r"\2:\1", "u@h"), "h:u")
check("re_split", re.split(r"\s+", "a  b c"), ["a", "b", "c"])
check("re_flags", re.findall(r"ab", "ABab", re.I), ["AB", "ab"])
check("re_named", re.search(r"(?P<x>\d+)", "v42").groupdict(), {"x": "42"})
check("re_alt", re.fullmatch(r"cat|dog", "dog").group(0), "dog")
check("re_repeat", re.match(r"a{2,3}", "aaaa").group(0), "aaa")
check("re_lazy", re.match(r"a+?", "aaa").group(0), "a")
check("re_lookahead", re.search(r"foo(?=bar)", "foobar").group(0), "foo")
check("re_lookbehind", re.search(r"(?<=foo)bar", "foobar").group(0), "bar")
check("re_backref", re.fullmatch(r"(\w+) \1", "hi hi").group(1), "hi")
check("re_escape", re.escape("a.b"), r"a\.b")
check("re_finditer", [m.group(0) for m in re.finditer(r"\d", "a1b2")], ["1", "2"])
# chdir and relative paths
saved_cwd = os.getcwd()
os.mkdir("/tmp/pp_io_conf_chdir")
os.chdir("/tmp/pp_io_conf_chdir")
check("cwd_after_chdir", os.getcwd().endswith("pp_io_conf_chdir"), True)
with open("rel.txt", "w") as f:
    f.write("relative")
check("rel_exists", os.path.exists("rel.txt"), True)
with open("rel.txt", "r") as f:
    check("rel_read", f.read(), "relative")
os.remove("rel.txt")
os.chdir(saved_cwd)
os.rmdir("/tmp/pp_io_conf_chdir")
check("cwd_restored", os.getcwd() == saved_cwd, True)

# integration with other stdlib modules built on re/io
import json, textwrap
text = "The quick brown fox jumps over the lazy dog. " * 2
check("textwrap_fill", textwrap.fill(text, width=30), "The quick brown fox jumps over\nthe lazy dog. The quick brown\nfox jumps over the lazy dog.")
check("json_roundtrip", json.loads(json.dumps({"x": [1, 2, {"y": "z"}]})), {"x": [1, 2, {"y": "z"}]})
check("json_decode", json.loads("[1, 2.5, true, null, \"hi\"]"), [1, 2.5, True, None, "hi"])
print("DONE")

# csv fast-path and dialect edge cases
import csv
cbuf = io.StringIO()
cw = csv.writer(cbuf)
check("csv_writer_types", (cw.writerow([None, True, False, -7, 1.5]), cw.writerow([])),
      (20, 2))
check("csv_writer_escapes", cw.writerow(["a,b", 'q"r', "line\nbreak"]) > 0, True)
check("csv_writer_out", cbuf.getvalue(),
      ",True,False,-7,1.5\r\n\r\n\"a,b\",\"q\"\"r\",\"line\nbreak\"\r\n")
check("csv_reader_crlf", list(csv.reader(io.StringIO(cbuf.getvalue()))),
      [["", "True", "False", "-7", "1.5"], [], ["a,b", 'q"r', "line\nbreak"]])
ubuf = io.StringIO("1,  two,3\r\n\n4,5,6\n")
check("csv_reader_unquoted", list(csv.reader(ubuf, skipinitialspace=True)),
      [["1", "two", "3"], [], ["4", "5", "6"]])
check("csv_reader_nonnum", list(csv.reader(io.StringIO("1,2.5,3\n"), quoting=csv.QUOTE_NONNUMERIC)),
      [[1.0, 2.5, 3.0]])
cbuf2 = io.StringIO()
csv.writer(cbuf2, delimiter=";", lineterminator="\n").writerows([["a;b", "c"], [1, None]])
check("csv_custom_dialect", cbuf2.getvalue(), '"a;b";c\n1;\n')
cbuf3 = io.StringIO()
csv.writer(cbuf3, quoting=csv.QUOTE_ALL).writerow(["a", 1, None])
check("csv_quote_all", cbuf3.getvalue(), '"a","1",""\r\n')

# StringIO overwrite/seek/closed edges
sio = io.StringIO()
check("sio_writes", (sio.write("abc"), sio.write(""), sio.write("def")), (3, 0, 3))
sio.seek(1)
check("sio_branch_write", sio.write("Z"), 1)
check("sio_branch_val", sio.getvalue(), "aZcdef")
check("sio_read_at", (sio.read(2), sio.tell()), ("cd", 4))
sio.seek(0, 2)
check("sio_append_end", (sio.write("!"), sio.getvalue()), (1, "aZcdef!"))
sio.close()
try:
    sio.write("x")
    check("sio_closed_err", "no error", "ValueError")
except ValueError:
    check("sio_closed_err", "ValueError", "ValueError")

# regex fast-path details
pm = re.match(r"^(INFO|WARN)\s+(\S+)\s+lat=(\d+)ms$", "WARN /api/x lat=42ms")
check("re_fast_groups", pm.groups(), ("WARN", "/api/x", "42"))
check("re_fast_group_one", (pm.group(1), pm[2], pm.group(0)), ("WARN", "/api/x", "WARN /api/x lat=42ms"))
check("re_fast_span", (pm.span(), pm.start(3), pm.end(3)), ((0, 20), 16, 18))
pm2 = re.match(r"(a)|(b)", "b")
check("re_fast_unmatched", (pm2.groups(), pm2.groups("-"), pm2.group(1)), ((None, "b"), ("-", "b"), None))
pm3 = re.match(r"(?P<k>\w+)=(?P<v>\d+)", "key=123")
check("re_fast_named", (pm3.groupdict(), pm3.group("v"), pm3.groups()), ({"k": "key", "v": "123"}, "123", ("key", "123")))
check("re_fast_nomatch", re.match(r"^abc$", "abcd"), None)
check("re_fast_bytes_fallback", re.match(rb"^a(\d+)$", b"a12").groups(), (b"12",))

# simple percent formatting fast path and fallbacks
check("pct_fast", "%s=%d!" % ("x", 7), "x=7!")
check("pct_types", "%s %s %s %d %d" % (None, 1.5, True, True, False), "None 1.5 True 1 0")
check("pct_literal", "a%%b%d" % (3,), "a%b3")
check("pct_width_fallback", "%05d %s" % (7, "y"), "00007 y")
try:
    "%d" % "x"
    check("pct_bad_type", "no error", "TypeError")
except TypeError:
    check("pct_bad_type", "TypeError", "TypeError")
print("DONE")
