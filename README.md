# SATS

[![arXiv:2612.23962](https://img.shields.io/badge/arXiv-2612.23962-b31b1b?style=plastic)](https://arxiv.org/abs/2612.23962)

SATS optimizes quantum oracle sketching circuits by batching phase updates,
searching over reversible address transformations, and synthesizing an ESOP
cover for each batch. This repository contains the implementation and benchmark
experiments.

**Paper:** [Circuit Optimization for Quantum Oracle Sketching via Address Transformations and ESOP Synthesis](https://arxiv.org/abs/2612.23962)

## Repository layout

- `algo/`: the SATS, ESOP, EPOE, and optional ABC backends.
- `experiments/`: experiment runners, analyzers, and plotting scripts.
- `results/`: checked-in tables and metadata used by the paper.
- `doc/`: the paper source, bibliography, figures, and compiled PDF.
- `notebook.ipynb`: a small SATS(Merge) example that does not require ABC.
- `scripts/install_abc.py`: optional Linux/WSL builder for the pinned ABC source.

## Install

Use Python 3.12 or a compatible recent Python version and install the pinned
Python dependencies:

```sh
python -m pip install -r requirements.txt
```

The core SATS(Merge) implementation does not require ABC. The ABC-based
experiments require Linux or WSL, a C/C++ build toolchain, and the optional
installation step:

```sh
python scripts/install_abc.py
```

The installer verifies the pinned ABC archive before building it. The ABC
binary is intentionally kept out of Git and is ignored under `tools/`.

## Minimal example

From the repository root:

```sh
python -c "from algo.sats import sats; print(sats(3, [0, 3, 5], method='merge', seed=0, time_limit=1))"
```

The same example is available in `notebook.ipynb`.

## Results and figures

The checked-in CSV files under `results/` are the paper tables. The stream
experiment keeps its summary tables, gate-frequency table, configuration, and
verification metadata; raw per-circuit records and the execution-source
snapshot are omitted from this public repository.

To regenerate the benchmark figures from the checked-in result tables, use a
LaTeX installation with `pdflatex` and the Latin Modern (`lmodern`) package:

```sh
python -B -m experiments.random_batches.plot results/paper-random
python -B -m experiments.streaming.plot results/paper-stream
```

The figures are written to `doc/figures/`. The experiment settings are in
`experiments/*/config.json`, and `results/README.md` describes the recorded
budgets and verification status.

## Citation

If you use SATS, please cite the [arXiv preprint](https://arxiv.org/abs/2612.23962).

```bibtex
@misc{chen2026sats,
  title         = {Circuit Optimization for Quantum Oracle Sketching via Address Transformations and {ESOP} Synthesis},
  author        = {Chen, Xue and Wu, Yadong and Yao, Juan},
  year          = {2026},
  eprint        = {2612.23962},
  archivePrefix = {arXiv},
  primaryClass  = {quant-ph},
  url           = {https://arxiv.org/abs/2612.23962}
}
```

## License

The SATS code is released under the MIT License; see [LICENSE](LICENSE).
Third-party Berkeley ABC code remains under its own license as described in
`dependencies.json`.
