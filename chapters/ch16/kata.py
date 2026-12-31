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


# a と b は、同じ型でなければ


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


def infer_App(env, e):
    f = infer(env, e.fun)
    a = infer(env, e.arg)
    r = fresh()
    need(fn(a, r), f, e)
    return r


# 答えの表：未知の番号 → 型
SUB = {}


# 外側だけ、読み替える
def walk(t):
    while isinstance(t, V) and t.id in SUB:
        t = SUB[t.id]
    return t


# 奥まで、読み替える
def full(t):
    t = walk(t)
    if isinstance(t, V):
        return t
    return T(t.name, tuple(map(full, t.args)))


# 未知 v が、t の中に出てくるか


def clash(a, b, e):
    raise Mistake(f"{show(full(b))} のはずが "
                  f"{show(full(a))}", e.pos)


# a と b を、同じ型にする
def unify(a, b, e):
    a, b = walk(a), walk(b)
    if a is b or isinstance(a, V) and a == b:
        # 消す
        return
    if isinstance(a, V) or isinstance(b, V):
        v, t = (a, b) if isinstance(a, V) else (b, a)
        # 出現検査
        if occurs(v, t):
            clash(a, b, e)
        # 書く
        SUB[v.id] = t
    elif (a.name, len(a.args)) != (b.name, len(b.args)):
        # 頭が違う
        clash(a, b, e)
    else:
        for x, y in zip(a.args, b.args):
            # ばらす
            unify(x, y, e)


# 次のプログラムのために、空にする


# 'a 'b … 'z 'a1 …
def letter(n):
    return T("'" + chr(97 + n % 26)
             + (str(n // 26) if n > 25 else ""))


# table にある型を、置き換える


# 残っている未知を、出てくる順に


def pretty(t):
    names = {v: letter(n) for n, v in enumerate(free(t))}
    return show(swap(t, names))


# 初めから使える名前（まだ無い）
ENV = {}


def solve():
    for a, b, e in EQS:
        unify(a, b, e)


def typeof(text):
    reset()
    t = infer(ENV, parse(text))
    solve()
    return pretty(t)


def report(text):
    try:
        return typeof(text)
    except Mistake as m:
        return f"× {m}"


# 検査器の答えと、動かした結果
def both(text):
    print("検査器 :", report(text))
    try:
        print("動かす :", look(run(parse(text))))
    except Stuck as s:
        print("動かす : 行き詰まり。", s)


# (関数の節, 引数の型)
SEEN = []


def infer_Fun(env, e):
    a = read_type(e.ann) if e.ann else fresh()
    SEEN.append((e, a))
    return fn(a, infer(env | {e.arg: a}, e.body))


# 型を、書き込める形に戻す
def to_ann(t):
    if not t.args:
        return t.name
    return (t.name, *map(to_ann, t.args))


# 書き込んで、check に渡す
def second_opinion(text):
    reset()
    SEEN.clear()
    e = parse(text)
    t = infer(ENV, e)
    solve()
    for v in [v for _, a in SEEN for v in free(a)]:
        # 残った未知は int にする
        unify(v, INT, e)
    for f, a in SEEN:
        f.ann = to_ann(full(a))
    return show(full(t)), show(check({}, e))


def show(t, strong=0):
    if isinstance(t, V):
        return f"t{t.id}"
    if t.name in ("->", "*"):
        a, b = t.args
        if t.name == "->":
            s = f"{show(a, 1)} -> {show(b)}"
        else:
            s = f"{show(a, 2)} * {show(b, 2)}"
        limit = 1 if t.name == "*" else 0
        return f"({s})" if strong > limit else s
    # int list など
    if t.args:
        return f"{show(t.args[0], 3)} {t.name}"
    return t.name


def listof(a):
    return T("list", (a,))


def infer_Nil(env, e):
    return listof(fresh())


def infer_Cons(env, e):
    a = infer(env, e.head)
    b = infer(env, e.tail)
    need(b, listof(a), e)
    return b


def infer_Pair(env, e):
    a = infer(env, e.left)
    return T("*", (a, infer(env, e.right)))


# 先; 後
def infer_Seq(env, e):
    infer(env, e.first)
    return infer(env, e.then)


# ためずに、その場で解く
def need(a, b, e):
    unify(a, b, e)


@dataclass(frozen=True)
# どんな vars についても、body
class All:
    vars: tuple
    body: T


# 環境に残っている未知
def free_env(env):
    out = {}
    for t in env.values():
        out |= free(t.body if isinstance(t, All) else t)
    return out


def inst(s):            # 具体化
    if not isinstance(s, All):
        return s
    return swap(s.body, {a: fresh() for a in s.vars})


def infer_Name(env, e):
    if e.name not in env:
        raise Mistake(f"{e.name} という名前は無い",
                      e.pos)
    return inst(env[e.name])


# 出てきた 'a などに、印を付ける
def scheme(text):
    vs = tuple(dict.fromkeys(
        map(T, re.findall(r"'\w+", text))))
    return All(vs, read_type(Parser(text).type()))


ENV |= {"fst": scheme("'a * 'b -> 'a"),
        "snd": scheme("'a * 'b -> 'b")}


# 代入 S を、型 t に当てる
def put(S, t):
    if isinstance(t, V):
        return S.get(t, t)
    if isinstance(t, All):
        return All(t.vars, put(S, t.body))
    return T(t.name, tuple(put(S, a) for a in t.args))


def put_env(S, A):
    return {x: put(S, t) for x, t in A.items()}


# S1 をしてから、S2 をする
def after(S2, S1):
    return S2 | {v: put(S2, t) for v, t in S1.items()}


# 単一化。代入を返す
def U(a, b):
    if a == b:
        return {}
    if isinstance(a, V):
        if a in free(b):
            raise Mistake("出現検査")
        return {a: b}
    if isinstance(b, V):
        return U(b, a)
    if (a.name, len(a.args)) != (b.name, len(b.args)):
        raise Mistake("頭が違う")
    S = {}
    for x, y in zip(a.args, b.args):
        S = after(U(put(S, x), put(S, y)), S)
    return S


def W(A, e):
    match e:
        # 1
        case Name(x):
            return {}, inst(A[x])
        # 2
        case App(e1, e2):
            S1, t1 = W(A, e1)
            S2, t2 = W(put_env(S1, A), e2)
            b = fresh()
            Vs = U(put(S2, t1), fn(t2, b))
            return after(Vs, after(S2, S1)), put(Vs, b)
        # 3
        case Fun(x, _, e1):
            b = fresh()
            S1, t1 = W(A | {x: b}, e1)
            return S1, fn(put(S1, b), t1)
        # 4
        case Let(x, e1, e2):
            S1, t1 = W(A, e1)
            A1 = put_env(S1, A)
            S2, t2 = W(A1 | {x: gen(A1, t1)}, e2)
            return after(S2, S1), t2


ENV |= {"ref": scheme("'a -> 'a ref"),
        "!": scheme("'a ref -> 'a"),
        ":=": scheme("'a ref -> 'a -> unit")}


# 動かさなくても、もう値の形か


# 未知 → '_weak1 など
WEAK = {}


# let x = e の x の型


# let 名前 = 式
def val(name, text):
    ENV[name] = a = let_type(ENV, parse(text))
    t = a.body if isinstance(a, All) else a
    for v in free(t):
        n = len(WEAK) + 1
        WEAK.setdefault(v, T(f"'_weak{n}"))
    print(f"val {name} : {show(swap(t, WEAK))}")


# 入り口に出てくる未知
def inlets(t, out=True):
    t = walk(t)
    if isinstance(t, V):
        return {} if out else {t: None}
    # 出口でも、入り口でもある
    if t.name == "ref":
        return free(t)
    found = {}
    for i, a in enumerate(t.args):
        left = t.name == "->" and i == 0
        found |= inlets(a, out and not left)
    return found


def infer_Let(env, e):
    a = let_type(env, e.value)
    return infer(env | {e.name: a}, e.body)


# 中の部分を、一つ一度ずつ
def parts(t):
    seen, todo = set(), [t]
    while todo:
        t = walk(todo.pop())
        if id(t) in seen:
            continue
        seen.add(id(t))
        yield t
        if isinstance(t, T):
            todo += reversed(t.args)


def free(t):
    return {v: None for v in parts(t)
            if isinstance(v, V)}


def swap(t, table):
    done = {}

    def go(t):
        t = walk(t)
        if isinstance(t, V) or not t.args:
            return table.get(t, t)
        if id(t) not in done:
            done[id(t)] = T(t.name,
                            tuple(map(go, t.args)))
        return done[id(t)]
    return go(t)


# 未知の番号 → 深さ
LEVEL = {}
# いまの深さ
DEPTH = 0


def fresh():
    v = V(next(COUNT))
    LEVEL[v.id] = DEPTH
    return v


def reset():
    global COUNT, DEPTH
    COUNT, DEPTH = count(1), 0
    EQS.clear()
    SUB.clear()


# レベルを、level 以下に下げる
def sink(vs, level):
    for v in vs:
        LEVEL[v.id] = min(LEVEL[v.id], level)


# 調べるついでに、下げる
def occurs(v, t):
    vs = free(t)
    sink(vs, LEVEL[v.id])
    return v in vs


# env は、もう見ない
def gen(env, t):
    vs = [v for v in free(t) if LEVEL[v.id] > DEPTH]
    if not vs:
        return t
    names = {v: letter(n) for n, v in enumerate(vs)}
    return All(tuple(names.values()), swap(t, names))


# 1 段深い所で、job をする
def inside(job):
    global DEPTH
    DEPTH += 1
    try:
        return job()
    finally:
        DEPTH -= 1


def let_type(env, e):
    a = inside(lambda: infer(env, e))
    # 入り口の未知は、下げて止める
    if not quiet(e):
        sink(inlets(a), DEPTH)
    return gen(env, a)


def infer_Rec(env, e):
    def job():
        a = fresh()
        env2 = env | {e.name: a}
        need(infer(env2, e.value), a, e.value)
        return a
    a = gen(env, inside(job))
    return infer(env | {e.name: a}, e.body)


# 第8章の gen
def by_env(env, t):
    fixed = free_env(env)
    vs = [v for v in free(t) if v not in fixed]
    names = {v: letter(n) for n, v in enumerate(vs)}
    return All(tuple(names.values()), swap(t, names))


# 第11章の let_type
def let_by_env(env, e):
    a = infer(env, e)
    if not quiet(e):
        env = env | {("入り口", v): v for v in inlets(a)}
    return by_env(env, a)


# 指した所に ^ を付けて、並べる
def marks(text, places):
    start = 1
    for line in text.split("\n"):
        end = start + len(line)
        ps = [p - start for p in places
              if start <= p < end]
        print("  " + line)
        if ps:
            print("  " + "".join(
                "^" if i in ps else " "
                for i in range(max(ps) + 1)))
        start = end + 1


def point(text):
    try:
        print("  " + typeof(text))
    except Mistake as m:
        marks(text, [m.pos])
        print("  " + str(m))


# 木の節の位置を、外側から順に
def places(e):
    out = [e.pos]
    for part in vars(e).values():
        if hasattr(part, "pos"):
            out += places(part)
    return list(dict.fromkeys(out))


# off の位置の節を黙らせても、まだ断られるか
def fails(text, off):
    old = {k: globals()[k]
           for k in ("infer", "need", "quiet")}
    here = []

    def infer(env, e):
        # 黙った節の答えは、新しい未知
        if e.pos in off and isinstance(e, Name):
            return fresh()
        # 黙った fun は、書いてある型も忘れる
        if e.pos in off and isinstance(e, Fun):
            e = Fun(e.arg, None, e.body, e.pos)
        here.append(e.pos)
        t = old["infer"](env, e)
        here.pop()
        return fresh() if e.pos in off else t

    def need(a, b, e):
        if here[-1] not in off:
            old["need"](a, b, e)

    def quiet(e):
        return e.pos in off or old["quiet"](e)

    globals().update(infer=infer, need=need, quiet=quiet)
    try:
        typeof(text)
        return False
    except Mistake:
        return True
    finally:
        globals().update(old)


# 関わっている所だけを残す
def suspects(text):
    off = set()
    if not fails(text, off):
        return []
    todo = places(parse(text))
    for p in todo:
        if fails(text, off | {p}):
            off.add(p)
    return sorted(set(todo) - off)


OBJECT = T("object")


# a または b
def union(a, b):
    return T("|", (a, b))


# a の値を、b の値として使ってよいか
def below(a, b):
    if a == b or b == OBJECT:
        return True
    if a.name == "|":
        return all(below(x, b) for x in a.args)
    if b.name == "|":
        return any(below(a, x) for x in b.args)
    if a.name == b.name == "->":
        # 入り口は、向きが逆になる
        return (below(b.args[0], a.args[0])
                and below(a.args[1], b.args[1]))
    return False


# 上げる：型を答える
def synth(env, e):
    match e:
        case App(f, a):
            t = synth(env, f)
            if t.name != "->":
                raise Mistake("関数ではない", f.pos)
            against(env, a, t.args[0])
            return t.args[1]
        case Let(x, v, body):
            env = env | {x: synth(env, v)}
            return synth(env, body)
        case Op(op, a, b):
            against(env, a, INT)
            against(env, b, INT)
            return BOOL if op in "=<" else INT
        case If(c, a, b):
            against(env, c, BOOL)
            t = synth(env, a)
            against(env, b, t)
            return t
        case Fun(x, ann, body) if ann:
            a = read_type(ann)
            return fn(a, synth(env | {x: a}, body))
    # 残りは第2章のまま
    return check(env, e)


# 下げる：確かめる
def against(env, e, want):
    match e:
        case Fun(x, None, body) if want.name == "->":
            a, b = want.args
            against(env | {x: a}, body, b)
        case If(c, a, b):
            against(env, c, BOOL)
            against(env, a, want)
            against(env, b, want)
        case Let(x, v, body):
            env = env | {x: synth(env, v)}
            against(env, body, want)
        case _:
            same(synth(env, e), want, e)


def quiet(e):
    match e:
        case Int() | Bool() | Unit() | Nil() \
                | Name() | Fun():
            return True
        case Pair(a, b) | Cons(a, b) | Let(_, a, b) \
                | Rec(_, a, b) | If(_, a, b):
            return quiet(a) and quiet(b)
        case Match(s, a, _, _, b):
            return quiet(s) and quiet(a) and quiet(b)
        case Seq(_, b):
            return quiet(b)
    return False


def infer_Match(env, e):
    def job():
        a = fresh()
        need(infer(env, e.seq), listof(a), e.seq)
        return a
    # ここから先は、let と同じ
    a = inside(job)
    if not quiet(e.seq):
        sink(inlets(a), DEPTH)
    env2 = env | {e.h: gen(env, a),
                  e.t: gen(env, listof(a))}
    r = infer(env, e.empty)
    need(infer(env2, e.more), r, e.more)
    return r
