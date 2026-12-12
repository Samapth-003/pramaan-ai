# Engineering decisions

The v1 CLI and SDK stay available so existing SIDE C1 workflows can use saved files. A v2 request adds richer inputs without overloading v1 fields. Python 3.12 provides the local CPU implementation. JSON checkpoints avoid executable model serialization.

A local, single-head alignment encoder handles the supported relation grammar. Comparisons between numbers use exact arithmetic.

The repository retains the MIT grant in LICENSE. Installed direct dependency metadata lists FastAPI and setuptools under MIT, Uvicorn and HTTPX under BSD-3-Clause. NumPy training uses a distribution with BSD licensing and additional bundled component notices. Optional dependencies are installed separately. Review their full distribution notices before redistributing a built environment. No external benchmark dataset or third-party model weights are included.
