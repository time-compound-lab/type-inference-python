# 『型推論と型システム入門』のコード

Python で作る Hindley-Milner 型検査器　単一化から let 多相まで

Time & Compound Lab の本『型推論と型システム入門』（コール・デュケイド）に載っているコードの全部です。

## 手に入れ方

- 緑の「Code」ボタン →「Download ZIP」で、まとめて手に入ります。
- git を使うなら：`git clone https://github.com/time-compound-lab/type-inference-python.git`

## 動かし方

必要なもの：Python 3.10 以上（標準ライブラリだけ。3.12 で全部動かして確かめました）。ocaml.py と mutants.py を動かすときだけ、OCaml が要ります（5.5.2 で確かめました）

例：

```
cd chapters/ch16
python3 -c "from kata import *; print(typeof('fun f x -> f (f x)'))"
```

## フォルダ

`chapters/ch01`〜`ch16` は、各章の終わりの kata.py（検査器）と mame.py（題材の言語）です。どのフォルダも、それだけで動きます。`ocaml.py` は第16章の突き合わせ、`mutants.py` は 16.6 節、`check_slice.py` は 14.4 節の試験、`check_inputs.py` は本に無い入力での試験です。

## 使ってよい範囲

MIT ライセンスです。自由に写し、直し、使ってください。
