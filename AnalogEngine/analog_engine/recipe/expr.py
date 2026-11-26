"""Safe column expressions for recipes, e.g. "barren_pct.fillna(0) / 100" or "lat.abs() > 75".

Recipes can come from a browser, so expressions are never passed to eval(). They are parsed with
`ast` and walked by a small interpreter that only knows:

    names        columns of the table (plus the constants nan, pi, inf)
    numbers, strings, True / False / None, [lists] and (tuples)
    arithmetic   + - * / // % **        logic   & | ~        comparisons  < <= > >= == !=
    methods      col.fillna(0), .abs(), .clip(lower=, upper=), .isna(), .notna(), .between(a, b),
                 .rank(pct=True), .round(n), .where(cond, other), .mask(cond, other), .isin([...]),
                 .min() .max() .mean() .median() .sum() .quantile(q)
    functions    abs sqrt log log1p exp minimum maximum where

`and` / `or` / `not` do not work on columns: use & | ~ (with parentheses around comparisons).
"""

from __future__ import annotations

import ast
import operator
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

METHODS: frozenset[str] = frozenset({
    "fillna", "abs", "clip", "isna", "notna", "between", "rank", "round", "where", "mask", "isin",
    "min", "max", "mean", "median", "sum", "quantile",
})
FUNCTIONS: dict[str, Callable[..., Any]] = {
    "abs": np.abs, "sqrt": np.sqrt, "log": np.log, "log1p": np.log1p, "exp": np.exp,
    "minimum": np.minimum, "maximum": np.maximum, "where": np.where,
}
CONSTANTS: dict[str, float] = {"nan": float("nan"), "pi": float(np.pi), "inf": float("inf")}

_BINOPS: dict[type[ast.operator], Callable[[Any, Any], Any]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor,
}
_UNARY: dict[type[ast.unaryop], Callable[[Any], Any]] = {
    ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Invert: operator.invert,
}
_COMPARE: dict[type[ast.cmpop], Callable[[Any, Any], Any]] = {
    ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.Eq: operator.eq, ast.NotEq: operator.ne,
}
MAX_LENGTH: int = 2000
MAX_INT_POWER: int = 64  # 10 ** 10 ** 10 would hang the server


class ExprError(ValueError):
    """An expression that is not allowed, or that failed on the table."""


@dataclass(frozen=True)
class Expr:
    """A parsed expression. Call it with the table: expr(df) -> Series / array / scalar."""

    source: str
    tree: ast.Expression
    names: frozenset[str]
    """Columns the expression reads."""

    def __call__(self, table: Mapping[str, Any]) -> Any:
        try:
            return _eval(self.tree.body, table)
        except ExprError:
            raise
        except Exception as e:  # pandas / numpy errors -> one error type with the expression
            raise ExprError(f"{self.source!r}: {type(e).__name__}: {e}") from e


def parse(source: str) -> Expr:
    """Parse and check an expression (raises ExprError). The result is safe to call."""
    if not isinstance(source, str) or not source.strip():
        raise ExprError("empty expression")
    if len(source) > MAX_LENGTH:
        raise ExprError(f"expression longer than {MAX_LENGTH} characters")
    try:
        tree = ast.parse(source.strip(), mode="eval")
    except SyntaxError as e:
        raise ExprError(f"{source!r}: syntax error: {e.msg}") from e
    names: set[str] = set()
    _check(tree.body, names, source)
    return Expr(source, tree, frozenset(names))


# ----------------------------------------------------------------------------- checking
def _check(node: ast.AST, names: set[str], src: str) -> None:
    match node:
        case ast.Constant(value=v):
            if not isinstance(v, (int, float, str, bool, type(None))):
                raise ExprError(f"{src!r}: constant {v!r} not allowed")
        case ast.Name(id=name):
            if name.startswith("_"):
                raise ExprError(f"{src!r}: name {name!r} not allowed")
            if name not in CONSTANTS:
                names.add(name)
        case ast.BinOp(left=l, op=op, right=r):
            if type(op) not in _BINOPS:
                raise ExprError(f"{src!r}: operator {type(op).__name__} not allowed")
            _check(l, names, src)
            _check(r, names, src)
        case ast.UnaryOp(op=ast.Not()):
            raise ExprError(f"{src!r}: use ~ instead of `not` on columns")
        case ast.UnaryOp(op=op, operand=x):
            if type(op) not in _UNARY:
                raise ExprError(f"{src!r}: operator {type(op).__name__} not allowed")
            _check(x, names, src)
        case ast.BoolOp():
            raise ExprError(f"{src!r}: use & and | (with parentheses) instead of `and` / `or`")
        case ast.Compare(left=l, ops=ops, comparators=rs):
            for op in ops:
                if type(op) not in _COMPARE:
                    raise ExprError(f"{src!r}: comparison {type(op).__name__} not allowed (use .isin)")
            _check(l, names, src)
            for r in rs:
                _check(r, names, src)
        case ast.Call(func=func, args=args, keywords=kws):
            match func:
                case ast.Name(id=fname):
                    if fname not in FUNCTIONS:
                        raise ExprError(f"{src!r}: unknown function {fname!r}; "
                                        f"allowed: {sorted(FUNCTIONS)}")
                case ast.Attribute(value=obj, attr=attr):
                    if attr not in METHODS:
                        raise ExprError(f"{src!r}: method .{attr}() not allowed; allowed: {sorted(METHODS)}")
                    _check(obj, names, src)
                case _:
                    raise ExprError(f"{src!r}: only functions and column methods can be called")
            for a in args:
                if isinstance(a, ast.Starred):
                    raise ExprError(f"{src!r}: *args not allowed")
                _check(a, names, src)
            for kw in kws:
                if kw.arg is None:
                    raise ExprError(f"{src!r}: **kwargs not allowed")
                _check(kw.value, names, src)
        case ast.List(elts=elts) | ast.Tuple(elts=elts):
            for e in elts:
                _check(e, names, src)
        case ast.Attribute():
            raise ExprError(f"{src!r}: attributes are not allowed, only method calls like col.abs()")
        case _:
            raise ExprError(f"{src!r}: {type(node).__name__} not allowed")


# ----------------------------------------------------------------------------- evaluation
def _eval(node: ast.AST, table: Mapping[str, Any]) -> Any:
    match node:
        case ast.Constant(value=v):
            return v
        case ast.Name(id=name):
            if name in CONSTANTS:
                return CONSTANTS[name]
            if name not in table:
                raise ExprError(f"unknown column {name!r}")
            return table[name]
        case ast.BinOp(left=l, op=op, right=r):
            left, right = _eval(l, table), _eval(r, table)
            if isinstance(left, (str, list, tuple)) or isinstance(right, (str, list, tuple)):
                raise ExprError("arithmetic on strings / lists is not allowed")
            if isinstance(op, ast.Pow) and isinstance(right, int) and abs(right) > MAX_INT_POWER:
                raise ExprError(f"exponent larger than {MAX_INT_POWER}")
            return _BINOPS[type(op)](left, right)
        case ast.UnaryOp(op=op, operand=x):
            return _UNARY[type(op)](_eval(x, table))
        case ast.Compare(left=l, ops=ops, comparators=rs):
            left = _eval(l, table)
            result: Any = None
            for op, r in zip(ops, rs):  # a < b < c  ->  (a < b) & (b < c)
                right = _eval(r, table)
                part = _COMPARE[type(op)](left, right)
                result = part if result is None else result & part
                left = right
            return result
        case ast.Call(func=func, args=args, keywords=kws):
            a = [_eval(x, table) for x in args]
            kw = {k.arg: _eval(k.value, table) for k in kws if k.arg is not None}
            if isinstance(func, ast.Name):
                return FUNCTIONS[func.id](*a, **kw)
            assert isinstance(func, ast.Attribute)
            obj = _eval(func.value, table)
            method = getattr(obj, func.attr, None)
            if method is None:
                raise ExprError(f".{func.attr}() does not work on {type(obj).__name__}")
            return method(*a, **kw)
        case ast.List(elts=elts):
            return [_eval(e, table) for e in elts]
        case ast.Tuple(elts=elts):
            return tuple(_eval(e, table) for e in elts)
    raise ExprError(f"{type(node).__name__} not allowed")  # unreachable after parse()
