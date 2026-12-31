"""本に載せていない入力で、kata.py の関数を試す: python3 check_inputs.py
本文が言うこと（いちばん一般・必ず終わる・もう一人の検査器と同じ、など）を、総当たりとでたらめな入力で確かめる。"""
import itertools
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "chapters" / "ch16"), str(HERE)]
import kata  # noqa: E402
from kata import *  # noqa: E402,F403
from ocaml import dice  # noqa: E402

bad = 0


def ok(name, cond):
    global bad
    bad += not cond
    print("○" if cond else "✗", name)


r = random.Random(3)


def rtype(n, vs):
    if n <= 1 or r.random() < .3:
        return r.choice(vs + [INT, BOOL])
    k = r.choice(["->", "*", "list"])
    if k == "list":
        return listof(rtype(n - 1, vs))
    return T(k, (rtype(n // 2, vs), rtype(n // 2, vs)))


def put_all(t, table):
    if isinstance(t, V):
        return table[t.id]
    return T(t.name, tuple(put_all(a, table) for a in t.args))


def solve_pair(a, b):
    SUB.clear()
    try:
        unify(a, b, Int(1, 1))
        return True
    except Mistake:
        return False


# 単一化：小さい型を全部入れてみた答えと比べる（第4章）
small = [INT, BOOL, listof(INT), fn(INT, INT), fn(BOOL, INT), T("*", (INT, BOOL))]
good = general = 0
N = 1500
for _ in range(N):
    kata.reset()
    vs = [fresh() for _ in range(3)]
    a, b = rtype(6, vs), rtype(6, vs)
    hits = [dict(zip((1, 2, 3), c)) for c in itertools.product(small, repeat=3)
            if put_all(a, dict(zip((1, 2, 3), c))) == put_all(b, dict(zip((1, 2, 3), c)))]
    yes = solve_pair(a, b)
    good += (yes or not hits) and (not yes or full(a) == full(b))
    if yes:                       # どの解も、表の答えの具体例になっている
        answer = [full(v) for v in vs]
        for h in hits:
            SUB.clear()
            general += solve_pair(T("t", tuple(answer)), T("t", (h[1], h[2], h[3]))) is False
ok(f"単一化 {N} 組：解があれば見つけ、左右が同じになる", good == N)
ok("単一化：どの解も、見つけた解の具体例", general == 0)

# W と kata.py は、第10章の試験で。型を書き込んで check と比べる（第6章）は、let 多相の無い範囲だけ
# synth（第15章）：check が通すものは同じ型で通す。通したものは infer も通す
pool = ["int", "bool", "int -> int", "(int -> int) -> int"]


def note(rr, n, names):
    if n <= 1:
        return rr.choice(names + ["1", "true"])
    a, x = rr.randint(1, n - 1), rr.choice("xyzf")
    ann = f"({x} : {rr.choice(pool)})" if rr.random() < .6 else x
    return "(" + rr.choice([
        lambda: f"fun {ann} -> {note(rr, n - 1, names + [x] * 2)}",
        lambda: f"{note(rr, a, names)} {note(rr, n - a, names)}",
        lambda: f"{note(rr, a, names)} + {note(rr, n - a, names)}",
        lambda: f"if {note(rr, 1, names)} then {note(rr, a, names)} else {note(rr, n - a, names)}",
        lambda: f"let {x} = {note(rr, a, names)} in {note(rr, n - a, names + [x] * 2)}"])() + ")"


def ask(f, e):
    try:
        return show(f({}, e))
    except Mistake:
        return "×"


both_ok = more = wrong = 0
for _ in range(30000):
    text = note(r, r.randint(2, 9), [])
    e = parse(text)
    a, b = ask(check, e), ask(synth, e)
    wrong += a != "×" and a != b
    if b != "×":
        both_ok += 1
        more += a == "×"
        wrong += report(text).startswith("×")
ok(f"synth：check と食い違わず、通したものは infer も通す（{both_ok} 本、うち check が断るもの {more}）", wrong == 0)

# below（第15章）：値の集まりで考えた「含まれる」と同じか。関数の無い範囲は総当たり
base = [INT, BOOL, UNIT, OBJECT]
types = base + [union(a, b) for a in base for b in base]
sets = {INT: {1}, BOOL: {2}, UNIT: {3}, OBJECT: {1, 2, 3, 4}}
vals = lambda t: sets[t] if t in sets else vals(t.args[0]) | vals(t.args[1])
ok("below：値の集まりで見た答えと同じ", all(
    below(a, b) == (vals(a) <= vals(b)) for a in types for b in types if OBJECT not in (a.args + b.args)))
types += [fn(a, b) for a in types[:8] for b in types[:8]]
le = {(a, b) for a in types for b in types if below(a, b)}
ok("below：自分は自分の代わりに使え、二段つないでも成り立つ", all((a, a) in le for a in types) and all(
    (a, c) in le for a, b in le for c in types if (b, c) in le))

# 出現検査・共有（第5・12章）：深い型でも止まる
t = report("let rec f = fun x -> f in f")
ok("自分を返す関数は断る", t.startswith("×"))
for text, want in [("[]", "'a list"), ("fun x -> fun x -> x", "'a -> 'b -> 'b"),
                   ("let x = 1 in let x = true in x", "bool"),
                   ("match [] with [] -> 1 | x :: x -> 2", "int"),
                   ("(fun x -> x) (fun y -> y)", "'_1"),
                   ("fst (1, true) + snd (true, 2)", "int")]:
    got = report(text)
    ok(f"{text} : {got}", want == "'_1" and got == "'a -> 'a" or got == want)

# marks・suspects：改行・空の行・同じ印
ok("印：断られないものは空", suspects("1 + 2") == [] and suspects("()") == [])
ok("印：知らない名前", suspects("y + 1") == [1])
# 通ったものは行き詰まらない（引数の型を書いたプログラムも）
stuck = 0
for _ in range(20000):
    text = note(r, r.randint(2, 12), [])
    if not report(text).startswith("×"):
        try:
            run(parse(text))
        except Stuck:
            stuck += 1
        except RecursionError:
            pass
ok("引数の型を書いた式も、通ったら行き詰まらない（20,000 本）", stuck == 0)
# 箱があれば、再帰が無くても終わらない式が書ける（「再帰が無ければ必ず終わる」は、箱の無い範囲の話）
knot = "let r = ref (fun x -> x + 1) in let f = fun x -> !r x in let u = r := f in f 0"
try:
    run(parse(knot))
    endless = False
except RecursionError:
    endless = True
ok("箱だけで作った、終わらない式にも型が付く", report(knot) == "int" and endless)
sys.exit(bool(bad))
