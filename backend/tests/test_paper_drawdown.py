"""Form 10, A15: the paper agent reports its drawdown, not only its returns."""
from blocklens.live.resolver import drawdown


def test_running_total_never_falls():
    assert drawdown([0.5, 0.2, 1.0]) == {"max_drawdown": 0.0, "longest_losing_run": 0}


def test_worst_fall_is_measured_from_the_previous_peak():
    # running total: 1.0, 2.0, 1.5, 0.5, 3.0, 2.5 -> worst fall 2.0 -> 0.5
    r = drawdown([1.0, 1.0, -0.5, -1.0, 2.5, -0.5])
    assert r["max_drawdown"] == 1.5
    assert r["longest_losing_run"] == 2


def test_losses_from_the_start_count_against_zero():
    r = drawdown([-1.0, -1.0, 0.5])
    assert r["max_drawdown"] == 2.0
    assert r["longest_losing_run"] == 2


def test_a_flat_trade_is_a_losing_trade():
    # after a 3% round-trip cost, a zero return lost money
    assert drawdown([0.0, 0.0, 0.1])["longest_losing_run"] == 2


def test_no_trades():
    assert drawdown([]) == {"max_drawdown": 0.0, "longest_losing_run": 0}
