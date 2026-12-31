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


from itertools import count


@dataclass(frozen=True)
# 未知：まだ分からない、一つの型
class V:
    id: int


COUNT, EQS = count(1), []


def fresh():
    return V(next(COUNT))


# a と b は、同じ型でなければ
def need(a, b, e):
    EQS.append((a, b, e))


def show(t, strong=0):
    if isinstance(t, V):
        return f"t{t.id}"
    if t.name == "->":
        a, b = t.args
        s = f"{show(a, 1)} -> {show(b)}"
        return f"({s})" if strong > 0 else s
    return t.name


# Int なら infer_Int に回す
def infer(env, e):
    rule = globals()["infer_" + type(e).__name__]
    return rule(env, e)


def infer_Int(env, e):
    return INT


def infer_Bool(env, e):
    return BOOL


def infer_Unit(env, e):
    return UNIT


def infer_Name(env, e):
    if e.name not in env:
        raise Mistake(f"{e.name} という名前は無い",
                      e.pos)
    return env[e.name]


def infer_Op(env, e):
    need(infer(env, e.left), INT, e.left)
    need(infer(env, e.right), INT, e.right)
    return BOOL if e.op in "=<" else INT


def infer_If(env, e):
    need(infer(env, e.cond), BOOL, e.cond)
    a = infer(env, e.then)
    b = infer(env, e.other)
    need(b, a, e.other)
    return a


def infer_Fun(env, e):
    a = read_type(e.ann) if e.ann else fresh()
    return fn(a, infer(env | {e.arg: a}, e.body))


def infer_App(env, e):
    f = infer(env, e.fun)
    a = infer(env, e.arg)
    r = fresh()
    need(fn(a, r), f, e)
    return r


def infer_Let(env, e):
    a = infer(env, e.value)
    return infer(env | {e.name: a}, e.body)
