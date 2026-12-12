# PRAMAAN AI

PRAMAAN checks structured numeric claims against supplied source excerpts.
Every matched observation comes with its exact excerpt, source URL, and a
line number or DRISHTI DOM locator. It runs offline on Python 3.12+.

## Quick start

In PowerShell or the VS Code terminal on Windows, run:

```powershell
.\run.cmd
.\run.cmd examples\claims.json examples\sources.json --output verdicts.json
```

On Linux or macOS, run:

```sh
PYTHONPATH=src python3 -m pramaan examples/claims.json examples/sources.json
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

For the Windows test command, set `$env:PYTHONPATH = (Resolve-Path .\src).Path`
and run `py -3 -m unittest discover -s tests -v`.

## Input and output

The claims file is a JSON array. Each claim has a unique `id`, `subject`,
`period`, `metric`, `unit`, `operator`, and decimal string `value`. Valid
operators are `eq`, `gte`, `gt`, `lte`, and `lt`. For example, the sample
checks whether Aster's availability for 2026-Q4 is at least 99.9 percent.

A source file is a JSON array. Each source has an `id` and `publisher`, plus
either a `url` and UTF-8 `text` string or an embedded `drishti` v1 extraction
result. For pipe-formatted text or DRISHTI, each evidence line or passage
containing a pipe must follow this format.

```text
Aster | 2026-Q4 | availability | 99.95 | percent
```

The first three fields and the unit match literally after normalizing case and
whitespace. Numbers use plain decimal notation. Use the same units and period
labels throughout. Lines without pipes may contain readable source notes.
PRAMAAN rejects malformed evidence rows and repeated source IDs or URLs.

### Import CSV evidence

Save a UTF-8 CSV with this header and one observation per record.

```csv
subject,period,metric,value,unit
Aster,2026-Q4,availability,99.95,percent
```

Set `csv_file` in the source JSON to read a CSV beside the configuration file.
The SDK accepts inline CSV via `"format": "csv"` and `"text"`. PRAMAAN retains
the original CSV record and its line number or line range in the citation.
Try the bundled CSV example in PowerShell.

```powershell
.\run.cmd examples\claims.json examples\csv-sources.json --output verdicts.json
```

### Read the verdicts

| Verdict | Meaning |
| --- | --- |
| `supported` | All matching observations satisfy the comparison |
| `contradicted` | All matching observations fail the comparison |
| `conflicting` | Some matching observations satisfy the comparison and others fail it |
| `insufficient` | No observation matches the claim dimensions |

The JSON report includes `kind: pramaan_verdicts`, `schema_version: 1`, the
verdicts, and a count of each verdict in `summary`. A DRISHTI source uses
passage evidence and keeps its publication
timestamp when provided in the extraction result. The engine evaluates the
provided source text. The caller is responsible for acquiring and
authenticating the underlying sources.

## Python SDK

```python
from pramaan import verify

report = verify(claims, sources)
```

For package development, create a virtual environment, select its interpreter
in VS Code, and run `python -m pip install -e .`. The installed `pramaan`
command takes the same arguments as `python -m pramaan`.
