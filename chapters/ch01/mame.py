# mame.py
"""豆ML：この本の小さな言語。文字を読み、木にして、動かす。
型のことは、何も知らない。"""
import re
import sys
from dataclasses import make_dataclass

sys.setrecursionlimit(20000)


# ---- 木の節。pos は、文字の列の何文字目か ----
def node(name, *parts):
    return make_dataclass(
        name, [*parts, ("pos", int, 0)])


# 42
Int = node("Int", "n")
# true  false
Bool = node("Bool", "b")
# ()
Unit = node("Unit")
# x
Name = node("Name", "name")
# fun x -> 本体　（ann は、書いてあれば引数の型）
Fun = node("Fun", "arg", "ann", "body")
# 関数 引数
App = node("App", "fun", "arg")
# 左 + 右　（ほかに - * = <）
Op = node("Op", "op", "left", "right")
# if 条件 then 甲 else 乙
If = node("If", "cond", "then", "other")
# let x = 中身 in 本体　／　let rec f = 中身 in 本体
Let = node("Let", "name", "value", "body")
Rec = node("Rec", "name", "value", "body")
# []
Nil = node("Nil")
# 頭 :: 残り
Cons = node("Cons", "head", "tail")
# match 列 with [] -> 空 | h :: t -> 続き
Match = node("Match", "seq", "empty", "h", "t", "more")
# (左, 右)
Pair = node("Pair", "left", "right")
# 先; 後
Seq = node("Seq", "first", "then")


# ---- 文字の列を、語に分ける ----
TOKEN = re.compile(r"""
    # 空白と注
    \s+ | \(\*.*?\*\)
    # 数と名前
  | (?P<w> \d+ | ['A-Za-z_][\w']*
      | -> | :: | := | [-+*=<>()\[\];,:|!] )
""", re.X | re.S)
WORDS = {"fun", "let", "rec", "in", "if", "then",
         "else", "match", "with", "true", "false"}
BASIC = {"int", "bool", "unit"}


class BadSyntax(Exception):
    pass


def tokens(text):
    out, i = [], 0
    while i < len(text):
        m = TOKEN.match(text, i)
        if not m:
            raise BadSyntax(f"{i + 1} 文字目："
                            f"{text[i]!r}")
        if m["w"]:
            out.append((m["w"], i + 1))
        i = m.end()
    return out + [("おわり", i + 1)]


def is_name(w):
    return bool(re.match(r"['A-Za-z_]", w)) \
        and w not in WORDS


# ---- 語の列を、木にする ----
class Parser:
    def __init__(self, text):
        self.toks, self.i = tokens(text), 0

    @property
    # いま見ている語
    def w(self):
        return self.toks[self.i][0]

    @property
    def pos(self):
        return self.toks[self.i][1]

    def next(self):
        self.i += 1
        return self.toks[self.i - 1][0]

    def eat(self, w):
        if self.w != w:
            raise BadSyntax(f"{self.pos} 文字目："
                            f"{w} のはずが {self.w}")
        return self.next()

    def name(self):
        if not is_name(self.w):
            raise BadSyntax(f"{self.pos} 文字目："
                            f"名前のはずが {self.w}")
        return self.next()

    # 先; 後
    def seq(self):
        e = self.expr()
        if self.w != ";":
            return e
        pos = self.pos
        self.next()
        return Seq(e, self.seq(), pos)

    def expr(self):
        pos = self.pos
        if self.w == "fun":
            self.next()
            args = self.args()
            self.eat("->")
            return funs(args, self.seq(), pos)
        if self.w == "let":
            self.next()
            rec = self.w == "rec" and self.next()
            name, args = self.name(), []
            if self.w != "=":
                args = self.args()
            self.eat("=")
            value = funs(args, self.seq(), pos)
            self.eat("in")
            if rec and not isinstance(value, Fun):
                raise BadSyntax(f"{pos} 文字目："
                                "let rec は関数だけ")
            make = Rec if rec else Let
            return make(name, value, self.seq(), pos)
        if self.w == "if":
            self.next()
            cond = self.seq()
            self.eat("then")
            then = self.expr()
            self.eat("else")
            return If(cond, then, self.expr(), pos)
        if self.w == "match":
            return self.match_()
        return self.binary(0)

    def match_(self):
        pos = self.pos
        self.next()
        seq = self.seq()
        for w in ("with", "[", "]", "->"):
            self.eat(w)
        empty = self.seq()
        self.eat("|")
        h = self.name()
        self.eat("::")
        t = self.name()
        self.eat("->")
        return Match(seq, empty, h, t, self.seq(), pos)

    # 弱い順。:= と :: は右から、ほかは左から組む
    LEVELS = [{":="}, {","}, {"=", "<"}, {"::"},
              {"+", "-"}, {"*"}]

    def binary(self, k):
        if k == len(self.LEVELS):
            return self.apply()
        left = self.binary(k + 1)
        while self.w in self.LEVELS[k]:
            pos, op = self.pos, self.next()
            if self.w in ("fun", "let", "if", "match"):
                right = self.expr()
            else:
                right = self.binary(
                    k if op in (":=", "::") else k + 1)
            if op == "::":
                left = Cons(left, right, pos)
            elif op == ",":
                left = Pair(left, right, pos)
                if self.w == ",":
                    raise BadSyntax(f"{self.pos} 文字目："
                                    "組は二つまで")
            # := という名前の関数
            elif op == ":=":
                left = App(App(Name(":=", pos), left,
                               pos), right, pos)
            else:
                left = Op(op, left, right, pos)
        return left

    def apply(self):
        e = self.atom()
        while self.w.isdigit() or is_name(self.w) \
                or self.w in ("(", "[", "!",
                              "true", "false"):
            pos = self.pos
            e = App(e, self.atom(), pos)
        return e

    def atom(self):
        pos, w = self.pos, self.next()
        if w.isdigit():
            return Int(int(w), pos)
        if w in ("true", "false"):
            return Bool(w == "true", pos)
        # ! という名前の関数
        if w == "!":
            return App(Name("!", pos), self.atom(), pos)
        if w == "[":
            return self.list_(pos)
        if w == "(":
            if self.w == ")":
                self.next()
                return Unit(pos)
            e = self.seq()
            self.eat(")")
            return e
        if is_name(w):
            return Name(w, pos)
        raise BadSyntax(f"{pos} 文字目：{w} は読めない")

    # [1; 2] は 1 :: 2 :: []
    def list_(self, pos):
        items = []
        while self.w != "]":
            items.append(self.expr())
            if self.w != "]":
                self.eat(";")
        self.next()
        e = Nil(pos)
        for item in reversed(items):
            e = Cons(item, e, item.pos)
        return e

    # x　または　(x : 型)
    def args(self):
        out = []
        while self.w == "(" or is_name(self.w):
            if is_name(self.w):
                out.append((self.next(), None))
                continue
            pos = self.pos
            self.next()
            x = self.name()
            self.eat(":")
            i, ann = self.i, self.type()
            # 'a などの型変数は、書けない
            if any(w[0] == "'" for w, _ in
                   self.toks[i:self.i]):
                raise BadSyntax(f"{pos} 文字目："
                                "型変数は書けない")
            out.append((x, ann))
            self.eat(")")
        if not out:
            # 引数が無い
            self.name()
        return out

    # 型は、"int" か ("->", 左, 右) の形にする
    def type(self):
        a = self.type_pair()
        if self.w != "->":
            return a
        self.next()
        return ("->", a, self.type())

    def type_pair(self):
        a = self.type_post()
        if self.w != "*":
            return a
        self.next()
        return ("*", a, self.type_post())

    def type_post(self):
        if self.w == "(":
            self.next()
            a = self.type()
            self.eat(")")
        else:
            pos, a = self.pos, self.name()
            if a[0] != "'" and a not in BASIC:
                raise BadSyntax(f"{pos} 文字目："
                                f"{a} という型は無い")
        while self.w in ("list", "ref"):
            a = (self.next(), a)
        return a


# fun x y -> … を重ねる
def funs(args, body, pos):
    for x, ann in reversed(args):
        body = Fun(x, ann, body, pos)
    return body


def parse(text):
    p = Parser(text)
    e = p.seq()
    p.eat("おわり")
    return e


# ---- 動かす ----
# 行き詰まり
class Stuck(Exception):
    pass


class Closure:
    def __init__(self, arg, body, env):
        self.arg, self.body, self.env = arg, body, env


# 参照。中身を書き換えられる
class Cell:
    def __init__(self, value):
        self.value = value


NIL = ("[]",)


# 値を文字にする
def look(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if v == ():
        return "()"
    if isinstance(v, Cell):
        return "{contents = " + look(v.value) + "}"
    if isinstance(v, tuple) and v[0] == "pair":
        return f"({look(v[1])}, {look(v[2])})"
    if isinstance(v, tuple):
        out = []
        while v != NIL:
            out.append(look(v[1]))
            v = v[2]
        return "[" + "; ".join(out) + "]"
    return "<fun>"


def number(v):
    if isinstance(v, bool) or not isinstance(v, int):
        raise Stuck(f"{look(v)} は数ではない")
    return v


def cell(v):
    if not isinstance(v, Cell):
        raise Stuck(f"{look(v)} は参照ではない")
    return v


def pair(v):
    if not (isinstance(v, tuple) and v[:1] == ("pair",)):
        raise Stuck(f"{look(v)} は組ではない")
    return v


def store(c, v):
    cell(c).value = v
    return ()


BUILTIN = {
    "fst": lambda p: pair(p)[1],
    "snd": lambda p: pair(p)[2],
    "ref": Cell,
    "!": lambda c: cell(c).value,
    ":=": lambda c: lambda v: store(c, v),
}


def call(f, v):
    if isinstance(f, Closure):
        return run(f.body, f.env | {f.arg: v})
    if callable(f):
        return f(v)
    raise Stuck(f"{look(f)} は関数ではない")


def run(e, env=BUILTIN):
    match e:
        case Int(n):
            return n
        case Bool(b):
            return b
        case Unit():
            return ()
        case Name(x):
            if x not in env:
                raise Stuck(f"{x} という名前は無い")
            return env[x]
        case Fun(x, _, body):
            return Closure(x, body, env)
        case App(f, a):
            f = run(f, env)
            return call(f, run(a, env))
        case Op(op, a, b):
            a = number(run(a, env))
            b = number(run(b, env))
            return {"+": a + b, "-": a - b, "*": a * b,
                    "=": a == b, "<": a < b}[op]
        case If(c, a, b):
            c = run(c, env)
            if not isinstance(c, bool):
                raise Stuck(f"{look(c)} は真偽ではない")
            return run(a if c else b, env)
        case Let(x, v, body):
            return run(body, env | {x: run(v, env)})
        case Rec(f, v, body):
            env = dict(env)
            env[f] = run(v, env)
            return run(body, env)
        case Nil():
            return NIL
        case Cons(h, t):
            h = run(h, env)
            return ("::", h, run(t, env))
        case Match(s, a, h, t, b):
            s = run(s, env)
            if s == NIL:
                return run(a, env)
            if not (isinstance(s, tuple)
                    and s[:1] == ("::",)):
                raise Stuck(f"{look(s)} はリストではない")
            return run(b, env | {h: s[1], t: s[2]})
        case Pair(a, b):
            a = run(a, env)
            return ("pair", a, run(b, env))
        case Seq(a, b):
            run(a, env)
            return run(b, env)
