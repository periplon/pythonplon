#!/usr/bin/env python3
"""Differential conformance checks for the pythonplon interactive REPL.

Runs scripted sessions through CPython and pythonplon using stdin pipes with
`-i` (and plain stdin-as-script without args), comparing stdout and exit
status and checking pythonplon-specific stderr markers.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCENARIOS = [
    dict(name="basic", args=["-i"], input="1+2\nx=10\nx*3\n", out="3\n30\n", rc=0),
    dict(name="semicolons_underscore", args=["-i"], input="1; 2\nNone\n_\n", out="1\n2\n2\n", rc=0),
    dict(name="multiline_def_class", args=["-i"],
         input="def square(x):\n    return x*x\n\nsquare(12)\nclass A:\n    def __init__(self):\n        self.v=3\n\nA().v\n",
         out="144\n3\n", rc=0),
    dict(name="one_line_suite_blank", args=["-i"],
         input='if True: print("one")\n\nprint("after")\n', out="one\nafter\n", rc=0),
    dict(name="continuations", args=["-i"],
         input='x = (1 +\n2)\nx\ns = """a\nb"""\ns\n1 + \\\n2\n',
         out="3\n'a\\nb'\n3\n", rc=0),
    dict(name="runtime_recovery", args=["-i"],
         input='print("before")\n1/0\nprint("after")\n', out="before\nafter\n", rc=0,
         err_contains=["Traceback (most recent call last):", "ZeroDivisionError: division by zero"]),
    dict(name="syntax_recovery", args=["-i"], input="1 +\n2\n", out="2\n", rc=0,
         err_contains=["SyntaxError"]),
    dict(name="imports_metadata_ps1", args=["-i"],
         input="import math\nmath.sqrt(16)\nimport sys\n(sys.argv[0], __name__, '__file__' in globals(), sys.ps1)\n",
         out="4.0\n('', '__main__', False, '>>> ')\n", rc=0),
    dict(name="block_expression_display", args=["-i"],
         input="if True:\n    1+1\n\n", out="2\n", rc=0),
    dict(name="eval_string_pool_sync", args=["-i"],
         input="eval('\"aaa\"')\neval('\"bbb\"')\neval('\"cccc\"')\n",
         out="'aaa'\n'bbb'\n'cccc'\n", rc=0),
    dict(name="sys_exit_code", args=["-i"], input="import sys\nsys.exit(7)\n", out="", rc=7,
         err_forbidden=["Traceback"]),
    dict(name="exit_zero", args=["-i"], input="exit()\n", out="", rc=0),
    dict(name="caught_system_exit", args=["-i"],
         input="try:\n    exit(4)\nexcept SystemExit:\n    print('caught')\n\n",
         out="caught\n", rc=0),
    dict(name="exit_string_message", args=["-i"], input="import sys\nsys.exit('bye')\n",
         out="", rc=1, err_contains=["bye"], err_forbidden=["Traceback"]),
    dict(name="quit_code", args=["-i"], input="quit(3)\n", out="", rc=3),
    dict(name="noargs_script_pipe", args=[], input='print("hi")\n1+2\n', out="hi\n", rc=0,
         err_exact=""),
    dict(name="noargs_error_pipe", args=[], input="print('before')\n1/0\nprint('after')\n",
         out="before\n", rc=1, err_contains=["ZeroDivisionError"]),
    dict(name="q_quiet_banner", args=["-q", "-i"], input="1+1\n", out="2\n", rc=0,
         err_forbidden=["Python 3.9.6 (pythonplon)"], err_contains=[">>> "]),
    dict(name="prompt_customization", args=["-q", "-i"],
         input="import sys\nsys.ps1 = '>> '\n3*3\n", out="9\n", rc=0,
         err_contains=[">> "]),
    dict(name="i_after_script", script="x = 41\nprint('script')\n", args=["-i", "{script}"],
         input="x + 1\n", out="script\n42\n", rc=0),
    dict(name="i_after_script_error", script="print('before')\n1/0\n", args=["-i", "{script}"],
         input="2+2\n", out="before\n4\n", rc=0,
         err_contains=["Traceback", "ZeroDivisionError"], err_forbidden=["Python 3.9.6 (pythonplon)"]),
    dict(name="i_after_c", args=["-i", "-c", "x=10; print('cmd')"], input="x*3\n",
         out="cmd\n30\n", rc=0, err_forbidden=["Python 3.9.6 (pythonplon)"]),
    dict(name="script_file_normal", script="print('normal')\n1+2\n", args=["{script}"],
         input="", out="normal\n", rc=0, err_exact=""),
    dict(name="exit_keyword", args=["-i"], input="exit(code=3)\n", out="", rc=3),
    dict(name="exit_extra_args_error", args=["-i"], input="exit(1,2)\n2+2\n", out="4\n", rc=0,
         err_contains=["TypeError"]),
    dict(name="sys_exit_keyword_error", args=["-i"],
         input="import sys\nsys.exit(code=5)\n2+2\n", out="4\n", rc=0, err_contains=["TypeError"]),
    dict(name="exit_big_int", args=["-i"], input="exit(2**100)\n", out="", rc=255,
         err_forbidden=["Traceback"]),
    dict(name="whitespace_blank_compound", args=["-i"],
         input="class A:\n    x=1\n    \n    y=2\n\nA.y\n", out="2\n", rc=0),
    dict(name="dedent_after_compound_error", args=["-i"],
         input="def f():\n    return 1\n    \nf()\n", out="", rc=0, err_contains=["SyntaxError"]),
    dict(name="one_line_suite_no_blank_error", args=["-i"],
         input="if True: print('one')\nprint('after')\n", out="", rc=0, err_contains=["SyntaxError"]),
    dict(name="i_after_script_file_removed", script="print('script', '__file__' in globals())\n",
         args=["-i", "{script}"], input="print('__file__' in globals())\n",
         out="script True\nFalse\n", rc=0),
    dict(name="cwd_import_c", files={"helper.py": "VAL = 'hello'\n"},
         args=["-c", "import helper; print(helper.VAL)"], input="", out="hello\n", rc=0, err_exact=""),
    dict(name="cwd_import_script", files={"helper.py": "VAL = 'hello'\n", "s.py": "import helper\nprint(helper.VAL)\n1+2\n"},
         args=["s.py"], input="", out="hello\n", rc=0, err_exact=""),
    dict(name="help_and_info", args=["-q", "-i"],
         input="help()\ncopyright\n", out_contains=["help utility", "Copyright (c)"], rc=0,
         cpython=False),
    dict(name="sys_path_empty", args=["-i"],
         input="import sys\nsys.path[0]\n", out="''\n", rc=0),
    dict(name="displayhook_override", args=["-q", "-i"],
         input='import sys\nsys.displayhook = lambda v: print("HK", repr(v))\n7\nNone\n',
         out="HK 7\nHK None\n", rc=0),
    dict(name="non_string_prompt", args=["-q", "-i"],
         input="import sys\nsys.ps1 = 7\n1+1\n", out="2\n", rc=0,
         err_contains=["7"], cpython=False),
    dict(name="help_builtin_format", args=["-q", "-i"], input="help(len)\n",
         out="Help on built-in function len in module builtins:\n\nlen(obj, /)\n    Return the number of items in a container.\n\n", rc=0),
    dict(name="credits_and_license_repr", args=["-q", "-i"],
         input="credits\nlicense\n", out_contains=["Thanks to CWI", "Type license() to see the full license text"], rc=0,
         cpython=False),
    dict(name="input_prompt_eof_error", args=["-q", "-i"],
         input='name = input("Name? ")\n', out="Name? ", rc=0,
         err_contains=["EOFError"], cpython=False),
    dict(name="stdin_shared_buffer", args=["-q", "-i"],
         input="import sys\nsys.stdin.readline()\nhello\n", out="'hello\\n'\n", rc=0,
         cpython=False),
    dict(name="stdin_read_all", args=["-q", "-i"],
         input="import sys\nsys.stdin.read()\nline one\nline two\n", out="'line one\\nline two\\n'\n", rc=0,
         cpython=False),
    dict(name="dynamic_exec_later_definition", args=["-i"],
         input="exec('def dyn():\\n    return later()')\ndef later():\n    return 41\n\ndyn() + 1\n",
         out="42\n", rc=0),
    dict(name="traceback_frames", args=["-q", "-i"],
         input="def f():\n    return g()\n\ndef g():\n    return 1/0\n\nf()\n", out="", rc=0,
         err_contains=["Traceback (most recent call last):", "in f", "in g", "ZeroDivisionError"], cpython=False),
    dict(name="syntax_caret", args=["-q", "-i"], input="1 +\n", out="", rc=0,
         err_contains=["^", "SyntaxError"], cpython=False),
    dict(name="c_input_stdin", args=["-c", "print(input())"], input="hello\n",
         out="hello\n", rc=0),
    dict(name="script_file_input_stdin", script="print(input())\n", args=["{script}"],
         input="hello\n", out="hello\n", rc=0, err_exact=""),
    dict(name="i_after_c_initial_input", args=["-i", "-c", "print('init', input())"],
         input="data\n", out="init data\n", rc=0),
    dict(name="stdin_unicode_read", args=["-q", "-i"],
         input="import sys\nsys.stdin.read(2)\né\n", out="'é\\n'\n", rc=0,
         cpython=False),
    dict(name="stdin_readline_size_shared", args=["-q", "-i"],
         input="import sys\nsys.stdin.readline(2)\nrest\n", out="'re'\n", rc=0,
         cpython=False),
]


def run(cmd, input_text, timeout=30, cwd=None):
    p = subprocess.run(cmd, input=input_text, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    return p.returncode, p.stdout, p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(ROOT, "pythonplon"))
    ap.add_argument("--oracle-python", default="python3")
    ap.add_argument("--filter", default="")
    ap.add_argument("--timeout", type=float, default=30.0)
    args = ap.parse_args()
    failed = 0
    ran = 0
    bin_path = os.path.abspath(args.bin)
    for sc in SCENARIOS:
        if args.filter and args.filter not in sc["name"]:
            continue
        ran += 1
        script_path = None
        argv = list(sc["args"])
        if "script" in sc:
            fd, script_path = tempfile.mkstemp(suffix=".py")
            with os.fdopen(fd, "w") as sf:
                sf.write(sc["script"])
            argv = [a.replace("{script}", script_path) for a in argv]
        workdir = None
        if "files" in sc:
            workdir = tempfile.mkdtemp(prefix="pythonplon-repl-")
            for rel, content in sc["files"].items():
                with open(os.path.join(workdir, rel), "w") as wf:
                    wf.write(content)
        cmd = [bin_path] + argv
        rc, out, err = run(cmd, sc["input"], args.timeout, cwd=workdir)
        problems = []
        if "out" in sc and out != sc["out"]:
            problems.append(f"stdout {out!r} != {sc['out']!r}")
        for part in sc.get("out_contains", []):
            if part not in out:
                problems.append(f"stdout missing {part!r}")
        if rc != sc["rc"]:
            problems.append(f"rc {rc} != {sc['rc']}")
        if "err_exact" in sc and err != sc["err_exact"]:
            problems.append(f"stderr {err!r} != {sc['err_exact']!r}")
        for part in sc.get("err_contains", []):
            if part not in err:
                problems.append(f"stderr missing {part!r}")
        for part in sc.get("err_forbidden", []):
            if part in err:
                problems.append(f"stderr unexpectedly contains {part!r}")
        if sc.get("cpython", True):
            orc, oout, oerr = run([args.oracle_python] + argv, sc["input"], args.timeout, cwd=workdir)
            if oout != out:
                problems.append(f"CPython stdout {oout!r} != {out!r}")
            if orc != rc:
                problems.append(f"CPython rc {orc} != {rc}")
        if script_path is not None:
            os.unlink(script_path)
        if workdir is not None:
            shutil.rmtree(workdir, ignore_errors=True)
        if problems:
            failed += 1
            print(f"FAIL {sc['name']}: " + "; ".join(problems))
            print("  stderr:", repr(err[:500]))
        else:
            print(f"PASS {sc['name']}")
    print(f"SUMMARY passed={ran - failed} failed={failed} total={ran}")
    return 0 if failed == 0 and ran > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
