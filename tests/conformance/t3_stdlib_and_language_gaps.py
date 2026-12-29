import os, sys, math, time, struct, zlib, hashlib, base64, codecs
import array, csv, io, json, itertools, enum, dataclasses, typing
import fractions, decimal, statistics, pathlib, subprocess

def check(label, got, want):
    if got == want:
        print("PASS", label, repr(got))
    else:
        print("FAIL", label, repr(got), "!=", repr(want))

# numeric and bytes builtins
check("int_to_bytes", (255).to_bytes(2, "big"), b"\x00\xff")
check("int_to_bytes_signed", (-1).to_bytes(1, "big", signed=True), b"\xff")
check("int_from_bytes", int.from_bytes(b"\xff", "big", signed=True), -1)
check("int_ratio", (3).as_integer_ratio(), (3, 1))
check("int_denominator", (3).denominator, 1)
check("int_index", (3).__index__(), 3)
check("bytes_expandtabs", b"a\tb".expandtabs(), b"a       b")
check("bytes_translate", b"ab".translate(bytes.maketrans(b"a", b"b")), b"bb")
check("bytes_isalnum", (b"a1".isalnum(), b"!".isalnum()), (True, False))
check("bytes_swapcase", b"Ab".swapcase(), b"aB")
check("bytes_percent", b"%d %s" % (3, b"x"), b"3 x")
check("str_percent_a", "%a" % "\u00e9", "'\\xe9'")

# memoryview
mv = memoryview(b"abc")
check("memoryview_len", len(mv), 3)
check("memoryview_index", mv[1], 98)
check("memoryview_tolist", mv.tolist(), [97, 98, 99])
check("memoryview_tobytes", mv.tobytes(), b"abc")
check("memoryview_format", mv.format, "B")

# math
check("math_sinh", round(math.sinh(1.0), 10), round((math.e - 1 / math.e) / 2, 10))
check("math_frexp", math.frexp(8.0), (0.5, 4))
check("math_hypot3", math.hypot(3, 4, 12), 13.0)
check("math_erf", round(math.erf(1.0), 6), 0.842701)

# time
t0 = time.gmtime(0)
check("time_gmtime", (t0.tm_year, t0.tm_mon, t0.tm_mday, t0.tm_wday, t0.tm_yday), (1970, 1, 1, 3, 1))
check("time_strftime", time.strftime("%Y-%m-%d %H:%M:%S", t0), "1970-01-01 00:00:00")
t1 = time.strptime("2020-02-29 12:34:56", "%Y-%m-%d %H:%M:%S")
check("time_strptime", (t1.tm_year, t1.tm_mon, t1.tm_mday, t1.tm_hour, t1.tm_min, t1.tm_sec, t1.tm_yday), (2020, 2, 29, 12, 34, 56, 60))
check("time_asctime", time.asctime(t0), "Thu Jan  1 00:00:00 1970")

# language semantics
w = 5
check("fstring_nested_spec", f"{3:>{w}}", "    3")
calls = []
def idx():
    calls.append(1)
    return 0
arr = [0]
arr[idx()] += 1
check("augassign_once", (arr, len(calls)), ([1], 1))
exec("pp_exec_value = 42")
check("exec_module_scope", pp_exec_value, 42)
check("eval_string_pool_1", eval('"aaa"'), "aaa")
check("eval_string_pool_2", eval('"bbb"'), "bbb")
check("eval_string_pool_3", eval('"cccc"'), "cccc")
check("eval_bytes_pool", eval('b"zzz"'), b"zzz")
code = compile("1 + 1", "<s>", "eval")
check("compile_eval", (eval(code), code.co_filename, code.co_name), (2, "<s>", "<module>"))
ns = {}
exec(compile("pp_z = 5", "<s>", "exec"), ns)
check("compile_exec", ns["pp_z"], 5)

# enum / dataclasses / typing
class Color(enum.Enum):
    RED = 1
    GREEN = 2
check("enum_members", (str(Color.RED), Color(2).name, list(Color)[0].value, Color["GREEN"].value), ("Color.RED", "GREEN", 1, 2))

@dataclasses.dataclass
class Point:
    x: int
    y: int = 2
pt = Point(1)
check("dataclass", (pt, pt.x, pt.y, Point(1, 5), pt == Point(1, 2)), (Point(1, 2), 1, 2, Point(1, 5), True))
check("typing_generic", str(typing.List[int]), "typing.List[int]")

# fractions / decimal / statistics
check("fraction_add", str(fractions.Fraction(1, 3) + fractions.Fraction(1, 6)), "1/2")
check("decimal_add", str(decimal.Decimal("1.5") + decimal.Decimal("2.5")), "4.0")
check("statistics", (statistics.mean([1, 2, 3]), statistics.median([1, 3, 2])), (2, 2))

# random determinism (algorithm independent)
a = __import__("random").Random(7)
b = __import__("random").Random(7)
check("random_same_seq", [a.randint(0, 10) for _ in range(4)] == [b.randint(0, 10) for _ in range(4)], True)
check("random_range", 0 <= __import__("random").Random(1).random() < 1.0, True)

# hashlib / base64 / codecs / struct / array / zlib
check("hash_md5", hashlib.md5(b"abc").hexdigest(), "900150983cd24fb0d6963f7d28e17f72")
check("hash_sha1", hashlib.sha1(b"abc").hexdigest(), "a9993e364706816aba3e25717850c26c9cd0d89d")
check("hash_sha256", hashlib.sha256(b"abc").hexdigest(), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
check("hash_sha512", hashlib.sha512(b"abc").hexdigest()[:16], "ddaf35a193617aba")
check("base64", (base64.b64encode(b"hello"), base64.b64decode("aGVsbG8=")), (b"aGVsbG8=", b"hello"))
check("codecs_hex", (codecs.decode(b"61", "hex"), codecs.encode(b"ab", "base64")), (b"a", b"YWI="))
check("struct", (struct.pack(">IH", 1, 2), struct.unpack("<i", b"\x01\x00\x00\x00")), (b"\x00\x00\x00\x01\x00\x02", (1,)))
check("array", (array.array("i", [1, 2, 3]).tolist(), array.array("h", [258]).tobytes()), ([1, 2, 3], b"\x02\x01"))
payload = b"hello zlib" * 20
check("zlib_roundtrip", zlib.decompress(zlib.compress(payload)) == payload, True)
check("zlib_crc", (zlib.crc32(b"abc"), zlib.adler32(b"abc")), (891568578, 38600999))

# csv / json / itertools / pathlib
buf = io.StringIO()
csv.writer(buf).writerow(["a", "b,c", 'd"e'])
check("csv_roundtrip", list(csv.reader(io.StringIO(buf.getvalue()))), [["a", "b,c", 'd"e']])
check("json", json.loads(json.dumps({"x": [1, 2.5, True, None]})), {"x": [1, 2.5, True, None]})
check("pathlib", str(pathlib.PurePath("a/b") / "c"), "a/b/c")

# os file descriptors and errors
p = "/tmp/pp_gaps_fd_test.txt"
try:
    os.remove(p)
except OSError:
    pass
fd = os.open(p, os.O_CREAT | os.O_RDWR | os.O_TRUNC, 0o600)
check("os_fd_write", os.write(fd, b"hello"), 5)
check("os_fd_lseek", os.lseek(fd, 0, os.SEEK_SET), 0)
check("os_fd_read", os.read(fd, 5), b"hello")
check("os_fd_fstat", os.fstat(fd).st_size, 5)
os.close(fd)
check("os_fd_exists", os.path.exists(p), True)
os.remove(p)
try:
    os.stat("/nonexistent_pp_gaps_path")
    check("os_error_class", "none", "FileNotFoundError")
except FileNotFoundError as e:
    check("os_error_class", type(e).__name__, "FileNotFoundError")
    check("os_error_attrs", (e.errno, e.filename), (2, "/nonexistent_pp_gaps_path"))

# subprocess
r = subprocess.run(["/bin/echo", "hello"], stdout=subprocess.PIPE, text=True)
check("subprocess_run", (r.returncode, r.stdout), (0, "hello\n"))
r2 = subprocess.run("printf abc", shell=True, stdout=subprocess.PIPE, text=True)
check("subprocess_shell", (r2.returncode, r2.stdout), (0, "abc"))

# additional language/stdlib completion
check("unicode_case", ("ÄÖÜ".lower(), "äöü".upper(), "ß".upper(), "ß".casefold(), "Σ".lower(), "İ".lower() == "i\u0307"), ("äöü", "ÄÖÜ", "SS", "ss", "σ", True))
check("unicode_pred", ("٣".isdecimal(), "٣".isdigit(), "²".isdigit(), "²".isdecimal(), "中文".isalpha(), "x\u00a0y".split()), (True, True, True, False, True, ["x", "y"]))
import ctypes
check("ctypes_types", (ctypes.sizeof(ctypes.c_int), ctypes.c_int(3).value, ctypes.c_ubyte(-1).value), (4, 3, 255))
class Pair(ctypes.Structure):
    _fields_ = [("a", ctypes.c_int), ("b", ctypes.c_int)]
pair = Pair(1, 2)
check("ctypes_struct", (pair.a, pair.b, ctypes.sizeof(Pair), bytes(ctypes.create_string_buffer(b"hi", 4))), (1, 2, 8, b"hi\x00\x00"))
import inspect
def sample_fn(a):
    return a + 1
check("inspect_getsource", inspect.getsource(sample_fn), "def sample_fn(a):\n    return a + 1\n")
import os as _os
_r, _w = _os.pipe()
check("os_pipe_roundtrip", (_os.write(_w, b"pipe"), _os.read(_r, 4)), (4, b"pipe"))
_os.close(_r)
_os.close(_w)
check("os_urandom", (len(_os.urandom(8)), isinstance(_os.urandom(4), bytes)), (8, True))
_f = "/tmp/pp_gaps_chmod_test.txt"
if _os.path.exists(_f):
    _os.remove(_f)
_fd = _os.open(_f, _os.O_CREAT | _os.O_RDWR, 0o600)
_os.close(_fd)
_os.chmod(_f, 0o600)
check("os_chmod", _os.stat(_f).st_mode & 0o777, 0o600)
_os.remove(_f)

# real OS threads
import threading, queue
_main_ident = threading.get_ident()
_lock = threading.Lock()
_shared = [0]
_worker_ids = []
_go = threading.Barrier(4)
def _worker():
    _go.wait()
    _worker_ids.append(threading.get_ident())
    for _i in range(50):
        with _lock:
            _shared[0] += 1
_ts = [threading.Thread(target=_worker) for _i in range(4)]
for _t in _ts:
    _t.start()
for _t in _ts:
    _t.join()
check("threads_lock_counter", _shared[0], 200)
check("threads_active_after_join", threading.active_count(), 1)
check("threads_distinct_idents", len(set(_worker_ids)) == 4 and all(x != _main_ident for x in _worker_ids), True)
check("threads_names_alive", all(not t.is_alive() for t in _ts), True)
_loc = threading.local()
_loc.v = "main"
_seen = []
def _local_worker():
    _loc.v = "worker"
    _seen.append(_loc.v)
_lt = threading.Thread(target=_local_worker)
_lt.start(); _lt.join()
check("threads_local", (_seen, _loc.v), (["worker"], "main"))
_ev = threading.Event()
_ev_res = []
def _wait_worker():
    _ev.wait()
    _ev_res.append("done")
_et = threading.Thread(target=_wait_worker)
_et.start(); _ev.set(); _et.join()
check("threads_event", _ev_res, ["done"])
_q = queue.Queue()
def _producer():
    for _i in range(4):
        _q.put(_i)
def _consumer():
    return [_q.get() for _i in range(4)]
_qt = threading.Thread(target=_producer)
_qres = []
_qt2 = threading.Thread(target=lambda: _qres.extend(_consumer()))
_qt.start(); _qt2.start(); _qt.join(); _qt2.join()
check("threads_queue", _qres, [0, 1, 2, 3])
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=2) as _ex:
    _vals = [f.result() for f in [_ex.submit(lambda x: x * x, i) for i in range(4)]]
check("threads_executor", _vals, [0, 1, 4, 9])

print("DONE")
