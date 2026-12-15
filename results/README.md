# Paper results

- `paper-random/`: random batches with a one-second search budget per method per batch; 3,000 shared input batches, four methods, and 12,000 result rows. `paired_results.csv` contains individual costs and input hashes; `summary.csv` contains 120 method/condition summaries with sample standard deviations.
- `paper-stream/`: the adopted streaming experiment at `0.1 * group_size` seconds per batch, using the current SATS(Merge) implementation. It covers 100 functions, six batch sizes, 600 function/batch-size conditions, and 66,036 batch circuits. The highest mean reduction is 32.8410% at g=64, with a 6.4-second budget per batch.

Each directory contains `verification.json`. The streaming results were
audited before release, and their aggregate costs were reconciled with all 600
stream summaries. `paper-stream/provenance.json` records the completed jobs
and aggregate artifact hashes. `config.json` contains the effective run
settings. Raw per-circuit records and the execution-source snapshot are not
distributed in this repository; the checked-in CSV tables are the public
results.

Run these commands from the project root to regenerate the paper figures:

```sh
python -B -m experiments.random_batches.plot results/paper-random
python -B -m experiments.streaming.plot results/paper-stream
```

The PDFs are written to `doc/figures/`. Both experiment configurations are in `experiments/`. The measurements used one CPU core and a 2 GiB address-space limit per solver process. The streaming search timer includes candidate acceptance verification but excludes worker initialization and subsequent auditing. Resource limits are configurable; to apply the recorded memory limit on Linux, set `memory_mib` to `2048` (the portable default is `null`). Wall-clock search results can vary with machine speed and scheduling.
