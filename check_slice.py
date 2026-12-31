"""第14章の suspects について本文が言うことを、でたらめなプログラムで試す: python3 check_slice.py [本数]

1. typeof が断る ⇔ suspects が印を返す（第14章と第16章の kata.py の両方で）
2. 印の無い所をでたらめに書き替えても、断られたまま（14.4 節の主張）
3. どの印も、そこを黙らせると通る（余りが無い）
   型を書いた引数も混ぜ、印の無い fun に書いてある型も替える（2027-01-01：混ぜていなかったので、
   印の外の型を直すと通るのに気づかなかった）
4. 引数の型に 'a や知らない名前を書くと、読み取りで断る（6.1 節）
"""
import copy
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def one(ch, count):
    sys.path[:0] = [str(HERE / "chapters" / ch), str(HERE)]
    import kata
    from kata import Fun, Int, Let, Mistake, Name, Rec, Match, Nil, fails, parse, suspects
    import mame
    from ocaml import dice

    TYPES = ["int", "bool", "unit", "int list", "int -> int"]

    def annotate(r, text):
        """半分のプログラムで、引数のいくつかに、でたらめな型を書く"""
        if r.random() < 0.5:
            return text
        return re.sub(r"fun (\w+) ->", lambda m: f"fun ({m[1]} : {r.choice(TYPES)}) ->"
                      if r.random() < 0.6 else m[0], text)

    def broken(e):
        real = kata.parse
        kata.parse = lambda _: e
        try:
            kata.typeof("")
            return False
        except Mistake:
            return True
        finally:
            kata.parse = real

    def slots(e, names, out):
        """書き替えてよい所（節の親・欄・そこで見える名前）を集める"""
        for k, part in vars(e).items():
            if not hasattr(part, "pos"):
                continue
            seen = names
            if isinstance(e, Fun) or isinstance(e, Rec) or isinstance(e, Let) and k == "body":
                seen = names + [e.arg if isinstance(e, Fun) else e.name]
            if isinstance(e, Match) and k == "more":
                seen = names + [e.h, e.t]
            out.append((e, k, seen))
            slots(part, seen, out)
        return out

    def rewrite(r, e, marks):
        """印を一つも含まない部分木を、いくつか、でたらめな式に替える"""
        e = copy.deepcopy(e)
        done = 0
        for _ in range(r.randint(1, 3)):
            free = [s for s in slots(e, [], []) if not marks & set(kata.places(getattr(s[0], s[1])))
                    and not (isinstance(s[0], Rec) and s[1] == "value")]
            if not free:
                break
            parent, k, names = r.choice(free)
            new = parse(dice(r, r.randint(1, 6), sorted(set(names))))
            for n in walk_nodes(new):
                n.pos = -1      # 新しい式には、印を付けない
            setattr(parent, k, new)
            done += 1
        return e if done else None

    def annotated(text, marks):
        """印の無い fun に書いてある型を、一つずつ、ほかの型に全部替える"""
        for f in [f for f in walk_nodes(parse(text)) if isinstance(f, Fun) and f.ann and f.pos not in marks]:
            for t in [None] + [mame.Parser(t).type() for t in TYPES]:
                e = parse(text)
                for g in walk_nodes(e):
                    if isinstance(g, Fun) and g.pos == f.pos and g.arg == f.arg:
                        g.ann = t
                if t != f.ann:
                    yield e

    def walk_nodes(e):
        yield e
        for part in vars(e).values():
            if hasattr(part, "pos"):
                yield from walk_nodes(part)

    r = random.Random(7)
    bad = tried = kept = 0
    for _ in range(count):
        text = annotate(r, dice(r, r.randint(3, 16), []))
        no = kata.report(text).startswith("×")
        marks = set(suspects(text))
        if no != bool(marks):
            print("✗ 断ることと印が食い違う", ch, text)
            bad += 1
        if not no:
            continue
        rest = set(kata.places(parse(text))) - marks
        for p in marks:
            if fails(text, rest | {p}):
                print("✗ 余りの印", ch, text)
                bad += 1
        for new in annotated(text, marks):
            tried += 1
            kept += broken(new)
            if not broken(new):
                print("✗ 印の外の型を直したら通った", ch, text, new)
                bad += 1
        for _ in range(4):
            new = rewrite(r, parse(text), marks)
            if new is None:
                break
            tried += 1
            kept += broken(new)
            if not broken(new):
                print("✗ 印の外を直したら通った", ch, text, new)
                bad += 1
    print(f"{ch}: {count} 本、書き替え {tried} 通り、断られたまま {kept}")
    for ann in ("'a", "foo", "list", "'a list", "int -> 'b"):
        try:
            parse(f"fun (x : {ann}) -> x")
            print("✗ 通った注釈", ann)
            bad += 1
        except mame.BadSyntax:
            pass
    for ann in ("int", "bool -> unit", "int list list", "(int * bool) ref"):
        parse(f"fun (x : {ann}) -> x")
    return bad


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit(bool(one(sys.argv[2], int(sys.argv[1]))))
    # 本を組むときの検査は、本の場所を引数に渡して呼ぶ。そのときは 500 本ずつ
    n = sys.argv[1] if len(sys.argv) > 1 else "3000"
    n = n if n.isdigit() else "500"
    runs = [subprocess.Popen([sys.executable, __file__, n, ch]) for ch in ("ch14", "ch16")]
    sys.exit(max([abs(r.wait()) for r in runs]))
