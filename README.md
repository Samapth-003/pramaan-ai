# PRAMAAN AI · 0.3.0

Checks controlled English and structured claims against local evidence. It preserves citations and conflicts, compares exact quantities, filters by time and can abstain.

## Run in VS Code

Extract the folder and open it in VS Code. Select Python 3.12 or newer. On Windows double-click **demo.cmd** or run these PowerShell commands.

```powershell
py -3 scripts/demo.py
.\run.cmd assess examples/assessment.json --output result.json
```

The demo checks four fictional claims. It equates INR 120 million with INR 12 crore, exposes conflicting backup statements, sets aside a forecast and refutes an uptime claim. Change the inputs in [the example](examples/assessment.json) and run the command again. Sample companies and .example sources are fictional. The demo runs offline with no key or packages.

On Linux or macOS use `python3 scripts/demo.py` and `PYTHONPATH=src python3 -m pramaan assess examples/assessment.json -o result.json`. The default `run.cmd` command also retains the [original v1 workflow](docs/legacy-v1.md).

## Python SDK

From the repository root install the project into a virtual environment. The core has no runtime dependencies beyond Python. The bundled model is installed with it.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
```

Select the virtual environment in VS Code, then run the example from the repository root.

```python
import json
from pathlib import Path
from pramaan import assess

data = json.loads(Path("examples/assessment.json").read_text(encoding="utf-8"))
result = assess(data)
print(result["summary"])
```

A local, single-head alignment encoder handles the supported relation grammar. Comparisons between numbers use exact arithmetic. [Design, algorithms and data contracts](docs/architecture.md) · [Test report](TEST_REPORT.md) · [Benchmarks](BENCHMARKS.md) · [Limitations](KNOWN_ISSUES.md)

## Optional local API

Run these commands from the project in PowerShell. The optional installation needs a package index. The generated key is valid for this server process. Keep it private.

```powershell
.\.venv\Scripts\python.exe -m pip install -c constraints-api.txt ".[api]"
$env:PRAMAAN_API_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
.\.venv\Scripts\python.exe -m uvicorn pramaan.api:create_app --factory --host 127.0.0.1 --port 8011
```

Use the same key in your client environment. To test both sides without managing keys, run `python scripts/api_check.py` in the environment with the API extra. It starts a temporary loopback service and shuts it down.

```powershell
$headers = @{Authorization = "Bearer $env:PRAMAAN_API_KEY"}
Invoke-RestMethod http://127.0.0.1:8011/v2/capabilities -Headers $headers
Invoke-RestMethod http://127.0.0.1:8011/v2/verify -Method Post -Headers $headers -ContentType "application/json" -Body (Get-Content examples/assessment.json -Raw)
```

The API supports one local operator. GET capabilities reports available actions. POST accepts the same inline JSON as the v2 SDK. Requests need bearer authorization and application/json for POST. Errors use 401 for missing credentials, 404 for unknown paths, 413 above 256 KiB, 415 for unsupported content types and 422 for invalid input or limits. Job failures may appear inside a 200 response. The API accepts no file paths for execution. Capture the request ID for diagnostics. See [security boundaries](SECURITY.md).

## Reproduce the checks

Use a Python 3.12+ environment and run the following inside the repository. API tests skip if the optional dependencies are missing. The benchmark uses its own fixtures. Training is optional.

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
python -m unittest discover -s tests -v
python scripts/coverage.py
python benchmarks/evaluate.py
```

Install NumPy 2.3.5 via the train extra before retraining. Run `python scripts/train.py` to rebuild the model from local train and development data. This overwrites the local checkpoint. Keep the shipped copy for comparisons. For editable source development use `python -m pip install -e .`.

## Four-engine integration

Arrange the extracted folders `drishti-ai`, `smriti-ai`, `pramaan-ai` and `tarka-ai` side by side or install their four wheels in a single environment. Run `python scripts/interoperability.py`. Override any folder with `--drishti`, `--smriti`, `--pramaan` or `--tarka`. Use only trusted local project directories.

DRISHTI extracts passages and the original publication timestamp from a local HTML file. SMRITI retrieves a second source. PRAMAAN checks three claims. TARKA rejects the option below the availability threshold. SMRITI then persists the decision in a temporary database and checks the reloaded JSON. The expected output is in [the integration capture](benchmarks/interoperability.json). Standalone use has no dependency on the other repositories.

## Docker and troubleshooting

The Dockerfile is supplied for local testing. With the key set in your environment, run these commands.

```powershell
docker build -t pramaan-ai:0.3.0 .
docker run --rm -e PRAMAAN_API_KEY -p 127.0.0.1:8011:8000 pramaan-ai:0.3.0
```

If imports fail, select the interpreter where the project was installed, or use the source launcher. If port 8011 is busy, change both port references. With no package index the core demo still works. No database migration is required. Optional SQLite evidence uses a caller-managed table.

## Source history

The release ZIP also carries `repository.bundle`, a local Git bundle with the original 0.2.0 snapshot and separate 0.3.0 commits, and a prebuilt wheel under `dist/`. Neither file is stored in the GitHub repository. With the ZIP, run `git clone repository.bundle ../pramaan-history` to inspect history, or install the wheel offline with `python -m pip install --no-index dist/pramaan_ai-0.3.0-py3-none-any.whl`.
