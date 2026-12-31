# kata.py


from dataclasses import dataclass

from mame import *


@dataclass(frozen=True)
class T:
    # int  bool  unit  ->
    name: str
    # -> なら (引数の型, 答えの型)
    args: tuple = ()


INT, BOOL, UNIT = T("int"), T("bool"), T("unit")


def fn(a, b):
    return T("->", (a, b))


def show(t, strong=0):
    if t.name == "->":
        a, b = t.args
        s = f"{show(a, 1)} -> {show(b)}"
        return f"({s})" if strong > 0 else s
    return t.name


# 型の間違い
class Mistake(Exception):
    def __init__(self, text, pos=0):
        super().__init__(text)
        self.pos = pos


# 書いてある型を、T にする
def read_type(ann):
    if isinstance(ann, str):
        return T(ann)
    return T(ann[0], tuple(map(read_type, ann[1:])))


def same(got, want, e):
    if got != want:
        raise Mistake(f"{show(want)} のはずが "
                      f"{show(got)}", e.pos)


def check(env, e):
    match e:
        case Int():
            return INT
        case Bool():
            return BOOL
        case Unit():
            return UNIT
        case Name(x):
            if x not in env:
                raise Mistake(f"{x} という名前は無い",
                              e.pos)
            return env[x]
        case Op(op, a, b):
            same(check(env, a), INT, a)
            same(check(env, b), INT, b)
            return BOOL if op in "=<" else INT
        case If(c, a, b):
            same(check(env, c), BOOL, c)
            t = check(env, a)
            same(check(env, b), t, b)
            return t
        case Fun(x, ann, body):
            if ann is None:
                raise Mistake(f"{x} の型が書いてない",
                              e.pos)
            a = read_type(ann)
            return fn(a, check(env | {x: a}, body))
        case App(f, a):
            t = check(env, f)
            if t.name != "->":
                raise Mistake(f"{show(t)} は関数ではない",
                              f.pos)
            same(check(env, a), t.args[0], a)
            return t.args[1]
        case Let(x, v, body):
            return check(env | {x: check(env, v)}, body)
