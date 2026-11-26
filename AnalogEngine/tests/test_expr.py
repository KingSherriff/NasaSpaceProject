import numpy as np
import pandas as pd
import pytest

from analog_engine.recipe.expr import ExprError, parse


@pytest.fixture
def df() -> pd.DataFrame:
    return pd.DataFrame({"a": [1.0, np.nan, 3.0], "b": [10.0, 20.0, 30.0], "lat": [-80.0, 0.0, 76.0]})


def test_arithmetic_and_methods(df: pd.DataFrame) -> None:
    out = parse("a.fillna(0) / 100")(df)
    assert out.tolist() == [0.01, 0.0, 0.03]
    assert parse("lat.abs() > 75")(df).tolist() == [True, False, True]
    assert parse("b.clip(lower=15)")(df).tolist() == [15.0, 20.0, 30.0]
    assert parse("b.rank(pct=True)")(df).tolist() == pytest.approx([1 / 3, 2 / 3, 1.0])


def test_same_as_pandas(df: pd.DataFrame) -> None:
    e = parse("b.mask(a.isna() & (b.fillna(0) + a.fillna(0) > 15), 0.0)")
    expected = df["b"].mask(df["a"].isna() & ((df["b"].fillna(0) + df["a"].fillna(0)) > 15), 0.0)
    pd.testing.assert_series_equal(e(df), expected)


def test_names_functions_constants(df: pd.DataFrame) -> None:
    e = parse("where(a.isna(), nan, log1p(b)) + pi * 0")
    assert e.names == {"a", "b"}
    out = e(df)
    assert np.isnan(out[1]) and out[0] == pytest.approx(np.log1p(10))


def test_chained_compare_and_isin(df: pd.DataFrame) -> None:
    assert parse("0 <= b <= 20")(df).tolist() == [True, True, False]
    assert parse("b.isin([10, 30])")(df).tolist() == [True, False, True]


@pytest.mark.parametrize("src", [
    "__import__('os')",
    "a.__class__",
    "a.to_csv('x')",
    "open('f')",
    "a and b",
    "not a",
    "[x for x in a]",
    "lambda: 1",
    "a[0]",
    "a if b else a",
    "a in b",
    "f(*a)",
    "_secret",
    "",
    "a +",
])
def test_rejected(src: str) -> None:
    with pytest.raises(ExprError):
        parse(src)


def test_runtime_guards(df: pd.DataFrame) -> None:
    with pytest.raises(ExprError, match="exponent"):
        parse("10 ** 10 ** 10")(df)
    with pytest.raises(ExprError, match="strings"):
        parse("'x' * 100")(df)
    with pytest.raises(ExprError, match="unknown column"):
        parse("missing + 1")(df)
