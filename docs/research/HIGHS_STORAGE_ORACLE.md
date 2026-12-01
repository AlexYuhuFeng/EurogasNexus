# HiGHS storage comparison

Test whether continuous inventory resolves the false infeasibility in #63
while preserving Nexus's existing inventory, efficiency, rate, terminal and
cashflow semantics. The model uses the repository's storage inputs and HiGHS
through SciPy's MILP interface. Per-period binary mode preserves the existing
rule that a dispatch can only inject or withdraw. A negative-price test
covers artificial cycling when efficiency is below one.

Use an isolated Python environment with the repo's dependencies and
`python -m pip install scipy==1.16.3`. From the repo root run:

```sh
python -m scripts.research.compare_storage_highs
python -m pytest -q tests/unit/test_research_storage_highs.py tests/optimization/test_storage_nomination.py
```

Validated on base `8e938049` with Python 3.11 and SciPy 1.16.3. The focused run
passed 15 tests. Without SciPy, the three optional oracle tests are skipped.

| Two-period fixture | Existing grid | HiGHS |
|---|---|---|
| 800 MWh range, 3 MWh daily injection cap, terminal 6 MWh | Default 4 MWh step reports infeasible | Optimal, injects 3+3 MWh, GBP -150 |
| Same facility, terminal 7 MWh | Infeasible | Infeasible |
| 200 MWh range, terminal 6 MWh | Optimal with 1 MWh default step | Optimal, GBP -150 |

A deliberately selected 1 MWh grid also recovers the first case and agrees on
the objective. These toy cases establish correctness evidence, not a speedup.
A warmed single run measured 0.18–0.46 ms for the grid and 0.88–1.13 ms for
HiGHS, including model assembly. HiGHS status 0 means optimal; status 2
means infeasible. Other statuses remain distinct, and the CLI does not report
a value for them.

The comparison is offline, with a 10-second solver limit. It introduces no
production dependency or dispatch path. SciPy is BSD-3-Clause and HiGHS is MIT.
Before a runtime decision, benchmark representative longer horizons, verify
independent feasibility residuals and tolerance on all returned schedules, and
review the exact wheel and bundled dependency notices.
