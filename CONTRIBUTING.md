# Contributing

A useful replication keeps the evaluation writers separate from policy development. Describe your decision rule before reporting scores. Fit any hyperparameters on the training group only. Use a new data split or dataset for confirmatory results if you have already inspected the test examples here.

For a transfer change, show the source review key, the old and new readings, and both rescues and regressions. For a journal change, include a minimal sequence of operations and what should happen after reopening the database. Please use invented examples for tests. Keep local decisions, credentials and private handwriting out of issues and pull requests.

Run these from the repository root in a Python 3.11 or 3.13 environment.

```sh
python -m pip install -r requirements-study.txt ruff==0.14.10 playwright==1.50.0
python -m playwright install chromium --only-shell
python -m unittest discover -s tests
python -m study.build
python examples/reproduce_digits.py
python tests/browser.py
ruff check inkrelay study tests examples
ruff format --check inkrelay study tests examples
```

Use `python -m study.build --output fresh/run` with a new destination to inspect differences. Edit source code and regenerate related artifacts together. Include provenance and redistribution terms for additional data.
