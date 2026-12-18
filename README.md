# Order flow forecasting and backtesting

Can changes in the best bid and ask predict a future price increase? This project generates synthetic quotes in C++20 and uses Python to fit logistic regression, select a trading rule and evaluate it after costs.

The same experiment runs twice. In one series, hidden buying or selling pressure influences both queue sizes and future price moves. In the null control, pressure still affects displayed sizes but has no effect on the next move.

![Test equity on synthetic signal and null data. Validation selects no trades on the null control, while a fixed cutoff loses 826.96 ticks.](order-flow-backtester/docs/equity.svg)

**Why use a control?** Both the model and a constant baseline classified 69.26% of the null test observations correctly. Flat and falling midprices share one class, so that accuracy was achievable by always predicting the majority class. A fixed trading rule still lost 826.96 ticks.

## Run locally

Use Make, a C++20 compiler and Python 3.9 or newer on Linux or macOS. All dependencies are in the C++ and Python standard libraries.

From the repository root, enter the project folder and run the tests and demo.

```sh
cd order-flow-backtester
make test
make demo
```

Open `results/signal/report.html` and `results/null/report.html` in a browser. The default run uses seed 42 with 12,000 quotes per series. To repeat with another seed, run `make demo ROWS=15000 SEED=73`. Save the current results elsewhere first if you need both sets.

To skip the C++ build, open a terminal in `order-flow-backtester/` and run the Python analysis on the bundled [sample quotes](order-flow-backtester/examples/quotes.csv).

```sh
python3 tools/analyze.py examples/quotes.csv --out results/example
```

## Held-out results

| Test metric | [Synthetic signal](order-flow-backtester/examples/signal/metrics.json) | [Null control](order-flow-backtester/examples/null/metrics.json) |
| --- | ---: | ---: |
| Logistic regression accuracy | 69.97% | 69.26% |
| Constant baseline accuracy | 60.19% | 69.26% |
| Model Brier score, lower is better | 0.1966 | 0.2129 |
| Baseline Brier score | 0.2397 | 0.2130 |
| Cutoff chosen on validation data | 0.52 | 1.00 (stay flat) |
| Completed round trips | 397 | 0 |
| Net ticks with selected cutoff | +39.12 | 0.00 |
| Maximum closed-trade drawdown in ticks | 63.72 | 0.00 |

The selected signal strategy made 55 ticks before fees. Each of the 397 round trips paid 0.02 ticks per side, leaving 39.12 ticks. Increasing the fee to 0.25 ticks per side on this seed brings the net result to **−143.50 ticks**. The following command repeats threshold selection at the higher cost.

```sh
python3 tools/analyze.py examples/quotes.csv --fee 0.25 --out results/high-fee
```

## From quotes to decisions

1. **Generate snapshots.** The [C++ generator](order-flow-backtester/src/generate.cpp) puts two orders on each side of the [order book](order-flow-backtester/include/book.hpp), records the best prices and aggregate sizes, then clears those orders. The signal and null series use the same seed.
2. **Build four features.** The [feature code](order-flow-backtester/tools/model.py) uses the current and previous snapshots to calculate queue imbalance, normalized order flow imbalance, the spread and the last midprice change. Queue imbalance measures the difference in displayed sizes divided by their sum. Order flow imbalance measures how the displayed queues changed as prices and sizes moved.
3. **Split in time.** Divide raw quotes into 60% training, 20% validation and 20% test periods. Keep every feature pair and its full target window within a single period. With the default settings this leaves 7,194 training, 2,394 validation and 2,394 test decisions.
4. **Estimate probabilities.** At row `t`, predict whether the midpoint at `t + 5` exceeds the midpoint at `t + 1`. Fit feature scaling and L2-regularized logistic regression using training rows only. The baseline uses the training fraction of upward moves.
5. **Select a rule.** Choose the symmetric probability cutoff with the highest validation P&L after fees. Higher cutoffs win ties. A cutoff of 1 means abstain. The separate 0.55 rule stays fixed for comparison.
6. **Simulate trades.** Buy at the ask and exit at the bid, or sell at the bid and cover at the ask. Trade one unit at a time, pay fees on both sides and skip new decisions through the exit row.

## Use another quote file

Supply a CSV for a single instrument and session. The first line must include the five columns shown below.

```csv
step,bid,bid_qty,ask,ask_qty
1,99,10,101,10
2,99,16,101,4
```

The snippet illustrates the format. The [reader](order-flow-backtester/tools/model.py) requires increasing integer steps, positive integer prices and sizes, and a bid strictly below the ask. Gaps in steps are allowed. Delays are measured in rows. Each split needs at least ten usable decisions, with both target classes present in training.

```sh
python3 tools/analyze.py examples/quotes.csv --lag 1 --horizon 5 --fee 0.02 --out results/custom
```

Change the input path to your file. The [analysis script](order-flow-backtester/tools/analyze.py) writes `metrics.json`, `predictions.csv`, `validation.csv`, `trades.csv`, `fixed_trades.csv` and `report.html`. A header-only trade ledger means the rule placed no trades. See the saved [signal](order-flow-backtester/examples/signal/) and [control](order-flow-backtester/examples/null/) examples.

## Checks and assumptions

The [tests](order-flow-backtester/tests/test_model.py) cover hand-calculated features, long and short execution, fees, trade overlap, malformed data, seeded generation and the command-line analysis. One test replaces the entire test period and checks that scaling, model coefficients and validation selection stay unchanged.

Labels can overlap even though trades cannot. Execution assumes one unit can always trade at the displayed price with no impact or borrow costs. Drawdown only updates when a trade closes. These results describe a controlled synthetic experiment with one seed and provide no evidence of live profitability.
