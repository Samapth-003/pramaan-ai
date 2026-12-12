# Validation report · 0.3.0

Debian 13, CPython 3.12.16, x86-64, 9 visible CPU cores, about 9.7 GiB visible memory. No GPU was used.

| Check | Local result |
| --- | --- |
| Original and expanded unittest suite, including API tests | 21 passed, no skips |
| Executable Python lines visited | 726/768 (94.53%) |
| API authorization | HTTP 401 without a token, HTTP 200 for an authorized example |
| Offline wheel | Installed with no index, imported in an isolated environment |
| Integration | DRISHTI 0.2.0, SMRITI 0.2.0, PRAMAAN 0.3.0, TARKA 0.3.0 passed the fictional service-provider case |

Run `python scripts/coverage.py` for CPython line-table coverage across the source package and CLI subprocesses. This is a line execution metric. Branch coverage and independent security review are outstanding. The optional API client warning is documented in KNOWN_ISSUES.md.

[Test log](benchmarks/test_log.txt) · [Line report](benchmarks/coverage.json) · [Loopback check](benchmarks/api_check.json) · [Integration result](benchmarks/interoperability.json) · [Dataset results](BENCHMARKS.md)
