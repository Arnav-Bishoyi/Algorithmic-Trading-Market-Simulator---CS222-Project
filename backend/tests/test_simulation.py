import statistics

from simulation.simulation import Simulation, SimulationConfig


def run(seed=0, steps=200, market_makers=0, momentum=0):
    config = SimulationConfig(num_steps=steps, seed=seed, num_market_makers=market_makers,
                              num_momentum_traders=momentum)
    return Simulation(config).run()


def average_spread(result):
    spreads = [s.spread for s in result.history if s.spread is not None]
    return statistics.mean(spreads)


def test_history_has_one_entry_per_step():
    result = run(steps=50)
    assert len(result.history) == 50
    assert [s.step for s in result.history] == list(range(50))


def test_same_seed_gives_identical_results():
    assert run(seed=7).history == run(seed=7).history
    assert run(seed=7, market_makers=3).history == run(seed=7, market_makers=3).history


def test_different_seeds_give_different_results():
    assert run(seed=1).history != run(seed=2).history


def test_prices_stay_positive_and_book_is_never_crossed():
    for mm in (0, 3):
        for stats in run(market_makers=mm).history:
            assert stats.price > 0
            if stats.spread is not None:
                assert stats.spread > 0


def test_money_and_shares_are_conserved():
    for mm in (0, 3):
        ledgers = run(market_makers=mm).ledgers.values()
        assert abs(sum(l.cash for l in ledgers)) < 1e-6
        assert sum(l.inventory for l in ledgers) == 0


def test_volume_matches_trades():
    result = run(market_makers=3)
    assert sum(s.volume for s in result.history) == sum(t.quantity for t in result.trades)


def test_old_orders_expire_so_depth_stays_bounded():
    result = run(steps=400)
    early = max(s.bid_depth + s.ask_depth for s in result.history[:100])
    late = max(s.bid_depth + s.ask_depth for s in result.history[300:])
    assert late < 2 * early  # without expiry, depth would keep growing


# ----- Behavioral tests: change the mix, check the direction -----
# Behavioral tests act as a benchmark for the model: they run the simulation over several seeds, change one input (e.g. number of market makers), and
# check that market statistics (spread, volatility) move in the expected direction. If the agents stopped doing their job, these would fail.

SEEDS = range(8)


def mean_over_seeds(market_makers, measure, momentum=0):
    return statistics.mean(
        measure(run(seed=s, steps=300, market_makers=market_makers, momentum=momentum))
        for s in SEEDS)


def price_changes(result):
    prices = [s.price for s in result.history]
    return [b - a for a, b in zip(prices, prices[1:])]


def autocorrelation(changes):
    """How much a price change tends to be followed by a change in the same direction."""
    mean = statistics.mean(changes)
    dev = [c - mean for c in changes]
    return sum(a * b for a, b in zip(dev, dev[1:])) / sum(d * d for d in dev)


def test_more_market_makers_means_narrower_spread():
    few = mean_over_seeds(1, average_spread)
    many = mean_over_seeds(5, average_spread)
    assert many < few


def test_more_market_makers_means_lower_price_volatility():
    def volatility(result):
        prices = [s.price for s in result.history]
        return statistics.pstdev(b - a for a, b in zip(prices, prices[1:]))

    assert mean_over_seeds(5, volatility) < mean_over_seeds(0, volatility)


def test_market_makers_keep_inventory_bounded():
    result = run(steps=300, market_makers=3)
    market_maker_ids = range(20, 23)  # IDs after the 20 noise traders
    for trader_id in market_maker_ids:
        assert abs(result.ledgers[trader_id].inventory) < 50


# ----- Momentum traders -----

def test_momentum_traders_conserve_money_and_shares():
    ledgers = run(market_makers=3, momentum=5).ledgers.values()
    assert abs(sum(l.cash for l in ledgers)) < 1e-6
    assert sum(l.inventory for l in ledgers) == 0


def test_price_stays_in_a_sane_range_with_momentum_traders():
    # The anchor to the starting price keeps trend-following from running away.
    for seed in SEEDS:
        result = run(seed=seed, steps=300, market_makers=3, momentum=10)
        assert all(50 < s.price < 150 for s in result.history)


def test_more_momentum_traders_means_higher_volatility():
    def volatility(result):
        return statistics.pstdev(price_changes(result))

    calm = mean_over_seeds(3, volatility, momentum=0)
    trending = mean_over_seeds(3, volatility, momentum=10)
    assert trending > calm


def test_more_momentum_traders_means_more_trending():
    def trend(result):
        return autocorrelation(price_changes(result))

    calm = mean_over_seeds(3, trend, momentum=0)
    trending = mean_over_seeds(3, trend, momentum=10)
    assert trending > calm