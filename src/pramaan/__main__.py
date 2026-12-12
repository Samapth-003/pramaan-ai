"""PRAMAAN's offline JSON command line."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import verify


def _load_sources(config):
    sources = json.loads(config.read_text(encoding="utf-8-sig"))
    if not isinstance(sources, list) or any(not isinstance(source, dict) for source in sources):
        raise ValueError("sources must be an array of objects.")
    input_paths = [config]
    for source in sources:
        if "csv_file" not in source:
            continue
        name = source.pop("csv_file")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("csv_file must be a nonempty path.")
        if "text" in source or "drishti" in source or source.get("format", "csv") != "csv":
            raise ValueError("csv_file requires a CSV source with no embedded text or DRISHTI result.")
        path = config.parent / name
        with path.open(encoding="utf-8-sig", newline="") as stream:
            source["text"] = stream.read()
        source["format"] = "csv"
        input_paths.append(path)
    return sources, input_paths


def _write_output(output, rendered, input_paths):
    output = output.resolve()
    if any(output == path.resolve() or (output.exists() and output.samefile(path)) for path in input_paths):
        raise ValueError("The output path must differ from every input file.")
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=output.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(rendered)
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _v2():
    from . import assess
    parser = argparse.ArgumentParser(description="Run a v2 task.")
    parser.add_argument("request",type=Path)
    parser.add_argument("-o","--output",type=Path)
    args = parser.parse_args(sys.argv[2:])
    try:
        result = assess(json.loads(args.request.read_text(encoding="utf-8-sig")))
        data = json.dumps(result,indent=2,allow_nan=False)+"\n"
        if args.output:
            _write_output(args.output,data,[args.request])
        else:
            print(data,end="")
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError, RecursionError) as exc:
        parser.exit(2,f"Invalid request {exc}\n")

def main():
    if sys.argv[1:2]==["assess"]:
        return _v2()
    parser = argparse.ArgumentParser(description="Verify structured claims against source excerpts.")
    parser.add_argument("claims", type=Path, help="JSON file containing an array of claims")
    parser.add_argument("sources", type=Path, help="JSON file containing an array of sources")
    parser.add_argument("-o", "--output", type=Path, help="Write the verdicts to a UTF-8 JSON file")
    args = parser.parse_args()
    try:
        sources, input_paths = _load_sources(args.sources)
        result = verify(
            json.loads(args.claims.read_text(encoding="utf-8-sig")),
            sources,
        )
        rendered = json.dumps(result, indent=2) + "\n"
        if args.output:
            _write_output(args.output, rendered, [args.claims, *input_paths])
        else:
            print(rendered, end="")
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(2, f"pramaan: {error}\n")


if __name__ == "__main__":
    main()
