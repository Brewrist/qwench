"""Reproducible, short-answer tasks with independent Python answer keys."""

import random
from datetime import datetime, timedelta

VERSION = "small-tasks-v1"


def suite(seed):
    r = random.Random(seed)
    rows = []

    def add(category, question, answer):
        rows.append(
            {
                "id": f"{category}-{len(rows) % 5 + 1}",
                "group": category,
                "question": question,
                "expected": str(answer),
            }
        )

    a, b, c, d = r.sample(range(11, 60), 4)
    add(
        "Math",
        f"A shop has {a} boxes of {b} pins. It sells {c} pins, then receives {d} boxes of {b} pins. How many loose pins would that make in total? Integer only.",
        (a + d) * b - c,
    )
    x, y, z = r.sample(range(41, 99), 3)
    add("Math", f"Compute ({x} * {y} + {z}) modulo 17. Reply with one integer.", (x * y + z) % 17)
    n = r.randrange(230, 750)
    add(
        "Math",
        f"{n} passengers need seats in vans with 13 seats each, including the driver's seat. Each has a separate driver. Minimum number of vans? Integer only.",
        (n + 11) // 12,
    )
    n = r.randrange(100, 500)
    add(
        "Math",
        f"A price of {n} dollars goes up 15% then down 20%. Return the final price with exactly two decimal places and no currency symbol.",
        f"{n * 92 // 100}.{n * 92 % 100:02d}",
    )
    t = datetime(2020, 1, 1, 21, r.randrange(60))
    m = r.randrange(200, 430)
    add(
        "Math",
        f"A clock shows {t:%H:%M}. What will it show {m} minutes later? Only HH:MM in 24-hour format.",
        (t + timedelta(minutes=m)).strftime("%H:%M"),
    )

    s = "".join(r.choices("ABCD", k=13))
    add("Strings", f"Reverse {s} exactly. Output only the reversed text.", s[::-1])
    add(
        "Strings",
        f"Take every third character of {s}, starting with character 2 (positions 2,5,8,... counting from 1). Return just the letters.",
        s[1::3],
    )
    s = "".join(r.choices("banana", k=22))
    add(
        "Strings",
        f"How many times does the substring 'an' occur in {s}? Reply with the integer alone.",
        s.count("an"),
    )
    s = "".join(r.choices("LMNPQR", k=17))
    add(
        "Strings",
        f"Remove duplicate letters from {s}, keeping each first occurrence in order. Output only the result.",
        "".join(dict.fromkeys(s)),
    )
    words = r.sample(
        "boat beat bee bear beard bean beans bend band barn bar bare barley".split(), 7
    )
    add(
        "Strings",
        f"Sort these words alphabetically. Reply comma-separated without spaces. {' '.join(words)}",
        ",".join(sorted(words)),
    )

    nums = [r.randrange(-5, 12) for _ in range(9)]
    add(
        "Python",
        f"What does Python print? Output only the value.\na={nums}\nprint(sum(a[-2:1:-2]))",
        sum(nums[-2:1:-2]),
    )
    k = r.randrange(2, 8)
    add(
        "Python",
        f"Give only the printed integer in Python.\nx={k}\nfor i in range(1,8):\n    x=(x*3+i)%19\nprint(x)",
        fold(k),
    )
    add(
        "Python",
        f"Give only the printed integer in Python.\na={nums}\nprint(sum(i*x for i,x in enumerate(a) if x%2))",
        sum(i * x for i, x in enumerate(nums) if x % 2),
    )
    add(
        "Python",
        f"Give only the printed integer in Python.\na={nums}\nb=a\nc=a[:]\nb[1]+=7\nprint(a[1]+c[1])",
        2 * nums[1] + 7,
    )
    add(
        "Python",
        f"Give only the printed integer in Python.\na={nums}\nprint(len({{x%5 for x in a if x>0}}))",
        len({x % 5 for x in nums if x > 0}),
    )

    vals = r.sample(range(10, 100), 9)
    add(
        "Rules",
        f"Take numbers in even positions (counting from 1) in {vals}. Return the second smallest of those as one integer.",
        sorted(vals[1::2])[1],
    )
    add(
        "Rules",
        f"From {vals}, keep only values that are odd OR greater than 50, but not both. Reply with their sum as one integer.",
        sum(x for x in vals if (x % 2 == 1) != (x > 50)),
    )
    letters = r.sample(list("ABCDEFGH"), 6)
    a, b, c, d, e, f = letters
    add(
        "Rules",
        f"A queue starts as {''.join(letters)} with front on the left. Move the last two together to the front preserving their order, then swap the second and fifth positions (1-based). Reply with the six letters only.",
        e + c + a + b + f + d,
    )
    names = r.sample("Ivy Bea Cal Dan Emi Fox".split(), 5)
    a, b, c, d, e = names
    add(
        "Rules",
        f"Five racers finish without ties. {b} beats {c}. {e} follows {d}. {a} beats {b}. {c} finishes before {d}. Who is third? Name alone.",
        c,
    )
    moves = r.choices(["N", "E", "S", "W"], k=15)
    add(
        "Rules",
        f"Start at (0,0). N adds one to y, E adds one to x, S and W do the opposite. Follow {''.join(moves)}. Output only x,y with no spaces.",
        f"{moves.count('E') - moves.count('W')},{moves.count('N') - moves.count('S')}",
    )
    return rows


def fold(x):
    for i in range(1, 8):
        x = (x * 3 + i) % 19
    return x
