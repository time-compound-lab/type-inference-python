import random
import sys

from kata import *


# 大きさ n くらいの、でたらめな式
def dice(r, n, names):
    def go(m, more=()):
        return dice(r, m, names + list(more))
    if n <= 1 or r.random() < 0.08:
        if names and r.random() < 0.75:
            return r.choice(names)
        return r.choice(["1", "2", "true", "[]", "()"])
    a = r.randint(1, max(1, n - 2))
    b, x = max(1, n - 1 - a), r.choice("xyzfg")
    e = r.choice([
        lambda: f"fun {x} -> {go(n - 1, x + x)}",
        lambda: f"fun {x} -> {go(n - 1, x + x)}",
        lambda: f"{go(a)} {go(b)}",
        lambda: f"{go(a)} {go(b)}",
        lambda: f"let {x} = {go(a)} in {go(b, x * 3)}",
        lambda: f"let {x} = {go(a)} in {go(b, x * 3)}",
        lambda: f"let rec {x} = fun h -> "
                f"{go(a, [x, 'h', 'h'])}"
                f" in {go(b, x * 3)}",
        lambda: f"{go(a)} {r.choice('+=<')} {go(b)}",
        lambda: f"if {go(1)} then {go(a)} else {go(b)}",
        lambda: f"{go(a)} :: {go(b)}",
        lambda: f"match {go(n // 3)} with [] -> "
                f"{go(a // 2)} | h :: t -> "
                f"{go(b // 2, 'ht')}",
        lambda: f"{go(a)}, {go(b)}",
        lambda: f"{r.choice(('fst', 'snd'))} "
                f"{go(n - 1)}",
        lambda: f"{r.choice(('ref', '!'))} {go(n - 1)}",
        lambda: f"{go(a)} := {go(b)}",
        lambda: f"{go(a)}; {go(b)}"])()
    return f"({e})"


import re
import subprocess


# まとめて渡し、型だけを読み取る
def ask_ocaml(texts):
    src = ("let (=) (a : int) (b : int) = a = b;;\n"
           "let (<) (a : int) (b : int) = a < b;;\n")
    for t in texts:
        src += (f'print_string "@@";;\n'
                f"let _t () = {t};;\n")
    p = subprocess.run(
        ["ocaml", "-noprompt", "-w", "-a"], input=src,
        capture_output=True, text=True)
    answers = []
    for out in p.stdout.split("@@")[1:]:
        m = re.search(r"unit -> (.*) = <fun>",
                      " ".join(out.split()))
        answers.append(m[1] if m else "×")
    return answers


def ours(text):
    t = report(text)
    return "×" if t.startswith("×") else t


def compare(seed, n, show_max=3):
    r = random.Random(seed)
    texts = []
    # 断るものは、2 割だけ残す
    while len(texts) < n:
        t = dice(r, r.randint(3, 22), [])
        if ours(t) != "×" or r.random() < 0.2:
            texts.append(t)
    typed = differ = 0
    for t, theirs in zip(texts, ask_ocaml(texts)):
        mine = ours(t)
        typed += mine != "×"
        if mine != theirs and f"({mine})" != theirs:
            differ += 1
            if differ <= show_max:
                print(t)
                print("  こちら：", mine)
                print("  本物　：", theirs)
    print(f"種 {seed} : {n} 本、"
          f"型付き {typed}、差 {differ}")


if __name__ == "__main__":
    for seed in map(int, sys.argv[2:]):
        compare(seed, int(sys.argv[1]))
