"""検査器をわざと壊し、OCaml との突き合わせが何本目で気づくかを数える。
    python code/mutants.py       （ocaml が PATH にあること。数分かかる）
kata.py は code/chapters/ch16、突き合わせは code/ocaml.py を使う。"""
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "chapters" / "ch16"), str(HERE)]
import kata  # noqa: E402
import ocaml  # noqa: E402
from kata import *  # noqa: E402,F403

LIMIT, BLOCK = 48000, 4000


def flip(t, out=True):          # 入り口の入り口を、出口に戻す
    t = walk(t)
    if isinstance(t, V):
        return {} if out else {t: None}
    if t.name == "ref":
        return free(t)
    found = {}
    for i, a in enumerate(t.args):
        found |= flip(a, out != (t.name == "->" and i == 0))
    return found


def narrow(e):                  # 第11章の quiet
    if isinstance(e, (Pair,)):
        return narrow(e.left) and narrow(e.right)
    if isinstance(e, Cons):
        return narrow(e.head) and narrow(e.tail)
    return isinstance(e, (Int, Bool, Unit, Nil, Name, Fun))


def if_one(env, e):             # 枝をそろえ忘れる
    need(infer(env, e.cond), BOOL, e.cond)
    a = infer(env, e.then)
    infer(env, e.other)
    return a


def no_sink(vs, level):
    return None


BREAK = {
    "if の枝をそろえ忘れる": {"infer_If": if_one},
    "レベルを下げ忘れる（第13章）": {"sink": no_sink},
    "値制限をしない（第11章）": {"quiet": lambda e: True},
    "入り口を止めない": {"inlets": lambda t, out=True: {}},
    "箱を、出口だけだと思う": {"inlets": None},
    "狭い quiet（第11章のまま）": {"quiet": narrow},
    "入り口の入り口を、出口に戻す": {"inlets": flip},
}


def no_ref(t, out=True):
    t = walk(t)
    if isinstance(t, V):
        return {} if out else {t: None}
    found = {}
    for i, a in enumerate(t.args):
        found |= no_ref(a, out and not (t.name == "->" and i == 0))
    return found


BREAK["箱を、出口だけだと思う"]["inlets"] = no_ref


def first(change, seed):
    """最初に食い違うのは何本目か（1 本ずつ数える。断られるものも数える）"""
    r, done = random.Random(seed), 0
    while done < LIMIT:
        texts = [ocaml.dice(r, r.randint(3, 22), []) for _ in range(BLOCK)]
        theirs = cache.setdefault((seed, done), None) or ocaml.ask_ocaml(texts)
        cache[seed, done] = theirs
        old = {k: getattr(kata, k) for k in change}
        for k, v in change.items():
            setattr(kata, k, v)
        try:
            for i, (t, o) in enumerate(zip(texts, theirs), 1):
                mine = ocaml.ours(t)
                if mine != o and f"({mine})" != o:
                    return done + i
        finally:
            for k, v in old.items():
                setattr(kata, k, v)
        done += BLOCK
    return None


cache = {}
if __name__ == "__main__":
    for name, change in BREAK.items():
        print(name, [first(change, seed) for seed in (1, 2, 3)], flush=True)
