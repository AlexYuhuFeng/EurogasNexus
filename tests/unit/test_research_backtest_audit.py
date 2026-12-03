"""Audit guards for the research backtest metrics (drawdown percent, Sharpe, trade order)."""

from eurogas_nexus.domain.research.backtest import BacktestInput, compute_backtest


def _run(trades: list[dict], **kwargs):
    return compute_backtest(BacktestInput(strategy_name="Audit", trades=trades, **kwargs))


def test_drawdown_percent_is_not_zero_when_the_deepest_fall_was_below_zero() -> None:
    """Curve 0 -> -50 -> +50: the 50 EUR fall came from the zero start, so it has no
    running-peak denominator. It used to report 0.0 %, i.e. "never drew down"."""

    result = _run([{"pnl_eur": -50.0}, {"pnl_eur": 100.0}])
    assert result.max_drawdown_eur == 50.0
    assert result.max_drawdown_pct is None
    assert any("capital_base_eur" in w for w in result.warnings)


def test_drawdown_percent_not_borrowed_from_a_smaller_later_fall() -> None:
    """Curve 0 -> -10 -> +10 -> +9: deepest fall 10 EUR from 0; the later 1 EUR fall
    from a 10 EUR peak (10 %) does not describe it."""

    result = _run([{"pnl_eur": -10.0}, {"pnl_eur": 20.0}, {"pnl_eur": -1.0}])
    assert result.max_drawdown_eur == 10.0
    assert result.max_drawdown_pct is None


def test_drawdown_percent_with_capital_base_still_reported() -> None:
    result = _run([{"pnl_eur": -50.0}, {"pnl_eur": 100.0}], capital_base_eur=500.0)
    assert result.max_drawdown_eur == 50.0
    assert result.max_drawdown_pct == 10.0


def test_flat_zero_curve_has_no_percent() -> None:
    result = _run([{"pnl_eur": 0.0}, {"pnl_eur": 0.0}])
    assert result.max_drawdown_eur == 0.0
    assert result.max_drawdown_pct is None


def test_sharpe_is_zero_for_zero_mean_with_dispersion() -> None:
    """Mean 0, sample sd 14.14: Sharpe 0.0, not None."""

    assert _run([{"pnl_eur": 10.0}, {"pnl_eur": -10.0}]).sharpe_ratio == 0.0


def test_sharpe_is_per_trade_and_says_so() -> None:
    """PnL 10, 20, 30: mean 20, sample sd 10, Sharpe 2.0 per trade (no sqrt(252))."""

    result = _run([{"pnl_eur": 10.0}, {"pnl_eur": 20.0}, {"pnl_eur": 30.0}])
    assert result.sharpe_ratio == 2.0
    assert any("not annualised" in a for a in result.assumptions)


def test_ties_count_in_the_denominator_of_win_rate() -> None:
    result = _run([{"pnl_eur": 10.0}, {"pnl_eur": 0.0}, {"pnl_eur": -5.0}])
    assert (result.win_count, result.loss_count, result.win_rate_pct) == (1, 1, 33.33)


def test_undated_trades_among_dated_ones_are_flagged() -> None:
    """The undated -30 sorts before the dated trades; the curve 0 -> -30 -> -25 -> -15
    gives a 30 EUR drawdown that submission order (+10, -30, +5) would put at 20."""

    result = _run([
        {"pnl_eur": 10.0, "date": "2026-01-02"},
        {"pnl_eur": -30.0},
        {"pnl_eur": 5.0, "date": "2026-01-01"},
    ])
    assert result.max_drawdown_eur == 30.0
    assert any("carry no date" in w for w in result.warnings)


def test_fully_dated_trades_raise_no_order_warning() -> None:
    result = _run([
        {"pnl_eur": 10.0, "date": "2026-01-02"},
        {"pnl_eur": 5.0, "date": "2026-01-01"},
    ])
    assert not any("carry no date" in w for w in result.warnings)
