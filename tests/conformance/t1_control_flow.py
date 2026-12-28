# Tier 1: if/elif/else, while, for, break, continue, loop else and nesting.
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


def classify(n):
    if n < 0:
        return "negative"
    elif n == 0:
        return "zero"
    else:
        return "positive"


check("if_negative", classify(-4), "negative")
check("if_zero", classify(0), "zero")
check("if_positive", classify(9), "positive")

x = 5
if x > 3:
    x = x * 2
check("if_mutates", x, 10)

# One-line if statements and nested if.
if True: result = "a"
else: result = "b"
check("inline_if", result, "a")

value = 0
if value == 0:
    if 1:
        value = 7
    else:
        value = 8
check("nested_if", value, 7)

# While loop accumulation.
total = 0
i = 1
while i <= 10:
    total += i
    i += 1
check("while_sum", total, 55)
check("while_final_i", i, 11)

# While with break.
j = 0
while True:
    j += 1
    if j == 5:
        break
check("while_break", j, 5)

# While with continue.
k = 0
evens = []
while k < 10:
    k += 1
    if k % 2 == 1:
        continue
    evens.append(k)
check("while_continue", evens, [2, 4, 6, 8, 10])

# While/else executes when no break.
w = 0
while w < 3:
    w += 1
else:
    w = 100
check("while_else_executes", w, 100)

# While/else skipped on break.
w2 = 0
while w2 < 5:
    w2 += 1
    if w2 == 2:
        break
else:
    w2 = -1
check("while_else_skipped", w2, 2)

# For over range.
sq = []
for n in range(5):
    sq.append(n * n)
check("for_range", sq, [0, 1, 4, 9, 16])

# For over list of strings.
seen = []
for word in ["a", "bb", "ccc"]:
    seen.append(len(word))
check("for_list", seen, [1, 2, 3])

# For with continue.
odd = []
for n in range(10):
    if n % 2 == 0:
        continue
    odd.append(n)
check("for_continue", odd, [1, 3, 5, 7, 9])

# For with break.
found = -1
for n in [3, 8, 12, 5]:
    if n > 10:
        found = n
        break
check("for_break", found, 12)

# For/else executes.
for n in [1, 2, 3]:
    pass
else:
    n = 99
check("for_else_executes", n, 99)

# For/else skipped on break.
flag = ""
for n in range(5):
    if n == 3:
        flag = "broke"
        break
else:
    flag = "completed"
check("for_else_skipped", flag, "broke")

# Nested loops with labeled-like break using flag.
pairs = []
for a in range(3):
    for b in range(3):
        if b > a:
            break
        pairs.append((a, b))
check("nested_break_inner", pairs, [(0, 0), (1, 0), (1, 1), (2, 0), (2, 1), (2, 2)])

# Break outer via flag.
hits = 0
stop = False
for a in range(4):
    for b in range(4):
        hits += 1
        if a + b == 3:
            stop = True
            break
    if stop:
        break
check("break_outer_flag", (a, b, hits), (0, 3, 4))

# Loop variable survives after loop.
for item in [10, 20, 30]:
    last = item
check("loop_var_after", last, 30)

# Empty loop does not run body.
count = 0
for item in []:
    count += 1
check("empty_for", count, 0)

# Range variants.
r1 = []
for n in range(2, 7):
    r1.append(n)
check("range_two_args", r1, [2, 3, 4, 5, 6])

r2 = []
for n in range(10, 0, -3):
    r2.append(n)
check("range_step_neg", r2, [10, 7, 4, 1])

# Nested while multiplication table row sums.
rows = []
for a in range(1, 4):
    row_sum = 0
    b = 1
    while b <= 4:
        row_sum += a * b
        b += 1
    rows.append(row_sum)
check("nested_while", rows, [10, 20, 30])

# Ternary inside loop.
labels = []
for n in [0, 1, 2, 3]:
    labels.append("even" if n % 2 == 0 else "odd")
check("ternary_loop", labels, ["even", "odd", "even", "odd"])

# pass statement in loop.
passes = 0
for _ in range(4):
    pass
    passes += 1
check("pass_in_loop", passes, 4)

# break with condition at first iteration.
first = None
for v in [7, 8, 9]:
    first = v
    break
check("break_first", first, 7)

# Additional edge cases.
def grade(n):
    if n >= 90:
        return "A"
    elif n >= 80:
        return "B"
    elif n >= 70:
        return "C"
    else:
        return "F"


check("elif_chain", [grade(95), grade(85), grade(75), grade(10)], ["A", "B", "C", "F"])

scores = []
for n in [0, 0, 1]:
    if n == 0:
        continue
    else:
        scores.append(n)
check("for_else_attached_continue", scores, [1])

odd_seen = []
w = 0
while w < 6:
    w += 1
    if w % 2 == 0:
        continue
    odd_seen.append(w)
check("while_mod_continue", odd_seen, [1, 3, 5])

running = 0
for n in range(1, 20):
    if n > 10:
        break
    running += n
check("break_before_sum", running, 55)

print("SUMMARY passed=%d failed=%d" % (passed, failed))
