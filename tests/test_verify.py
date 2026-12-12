import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from pramaan import verify


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
CLAIM = {
    "id": "uptime", "subject": "Aster", "period": "2026-Q4", "metric": "availability",
    "operator": "gte", "value": "99.900000000000000001", "unit": "percent",
}


def source(text, suffix="1"):
    return {"id": f"report-{suffix}", "publisher": "Demo", "url": f"https://demo.example/{suffix}", "text": text}


class VerifyTests(unittest.TestCase):
    def test_sample_exercises_every_verdict(self):
        claims = json.loads((EXAMPLES / "claims.json").read_text(encoding="utf-8"))
        sources = json.loads((EXAMPLES / "sources.json").read_text(encoding="utf-8"))
        report = verify(claims, sources)
        verdicts = {row["claim_id"]: row for row in report["verdicts"]}
        self.assertEqual(verdicts["aster-uptime"]["status"], "supported")
        self.assertEqual(verdicts["birch-uptime"]["status"], "contradicted")
        self.assertEqual(verdicts["aster-setup"]["status"], "conflicting")
        self.assertEqual(verdicts["aster-backup"]["status"], "insufficient")
        self.assertEqual(
            {c["source_id"] for c in verdicts["aster-setup"]["citations"]},
            {"aster-service-spec", "deployment-audit"},
        )
        self.assertEqual(report["summary"], {
            "supported": 4, "contradicted": 1, "conflicting": 1, "insufficient": 2,
        })

    def test_precision_dimensions_and_duplicate_facts(self):
        lines = [
            "aster | 2026-Q4 | AVAILABILITY | 99.900000000000000000 | percent",
            "Aster | 2026-Q4 | availability | 99.9 | percent",
            "Aster | 2026-Q3 | availability | 100 | percent",
            "Aster | 2026-Q4 | availability | 1 | ratio",
            "Birch | 2026-Q4 | availability | 100 | percent",
        ]
        [verdict] = verify([CLAIM], [source("\n".join(lines))])["verdicts"]
        self.assertEqual(verdict["status"], "contradicted")
        self.assertEqual(len(verdict["citations"]), 1)
        self.assertEqual(verdict["citations"][0]["location"], {"line": 1})
        self.assertEqual(verdict["citations"][0]["quote"], lines[0])

    def test_drishti_retains_locator_and_rejects_changed_quote(self):
        quote = "Aster | 2026-Q4 | availability | 100 | percent"
        evidence = {"field": "passages", "index": 0, "text": quote, "locator": "p:nth-of-type(1)"}
        document = {
            "schema_version": 1, "validation_status": "complete", "source_url": "file:///fixture.html",
            "data": {"passages": [quote], "publication_timestamp": "2026-12-01T09:00:00+05:30"},
            "evidence": [evidence],
        }
        sources = [{"id": "d1", "publisher": "Demo", "drishti": document}]
        [verdict] = verify([CLAIM], sources)["verdicts"]
        self.assertEqual(verdict["status"], "supported")
        self.assertEqual(verdict["citations"][0]["location"], {"locator": "p:nth-of-type(1)"})
        self.assertEqual(verdict["citations"][0]["published_at"], "2026-12-01T09:00:00+05:30")
        document["evidence"][0]["text"] = "Changed text."
        with self.assertRaisesRegex(ValueError, "passage and evidence text differ"):
            verify([CLAIM], sources)

    def test_bad_numbers_and_ambiguous_inputs_fail(self):
        with self.assertRaisesRegex(ValueError, "plain decimal string"):
            verify([CLAIM], [source("Aster | 2026-Q4 | availability | NaN | percent")])
        with self.assertRaisesRegex(ValueError, "Repeated claim"):
            verify([CLAIM, CLAIM], [])
        with self.assertRaisesRegex(ValueError, "Repeated source"):
            verify([CLAIM], [source(""), source("")])

    def test_bad_ports_and_urls_with_whitespace_are_rejected(self):
        for url in ("https://demo.example:abc/results", "https://demo.ex ample/results"):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "Invalid source URL"):
                verify([CLAIM], [{**source(""), "url": url}])

    def test_csv_preserves_exact_quoted_excerpt_and_multiline_span(self):
        excerpt = '"Aster, Inc",2026-Q4,"service\r\navailability",100,percent'
        text = "subject,period,metric,value,unit\r\n" + excerpt + "\r\n"
        claim = {**CLAIM, "subject": "Aster, Inc", "metric": "service availability"}
        report = verify([claim], [{**source(text), "format": "csv"}])
        [verdict] = report["verdicts"]
        [citation] = verdict["citations"]
        self.assertEqual(verdict["status"], "supported")
        self.assertEqual(citation["quote"], excerpt)
        self.assertEqual(citation["location"], {"line": 2, "end_line": 3})

    def test_invalid_csv_header_and_quotes_fail(self):
        with self.assertRaisesRegex(ValueError, "CSV header"):
            verify([CLAIM], [{**source("name,period,metric,value,unit"), "format": "csv"}])
        with self.assertRaisesRegex(ValueError, "Malformed CSV"):
            verify([CLAIM], [{
                **source('subject,period,metric,value,unit\n"Aster,2026-Q4,availability,100,percent'),
                "format": "csv",
            }])

    def test_cli_csv_file_is_relative_and_cannot_be_used_as_output(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            claims = root / "claims.json"
            config = root / "sources.json"
            csv = root / "demo.csv"
            claims.write_text(json.dumps([CLAIM]), encoding="utf-8")
            config.write_text(json.dumps([{
                "id": "demo-csv", "publisher": "Demo", "url": "https://demo.example/csv",
                "csv_file": csv.name,
            }]), encoding="utf-8")
            text = "subject,period,metric,value,unit\nAster,2026-Q4,availability,100,percent\n"
            csv.write_text(text, encoding="utf-8")
            command = [sys.executable, "-m", "pramaan", str(claims), str(config)]
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)["verdicts"][0]["status"], "supported")
            result = subprocess.run([*command, "-o", str(csv)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("must differ from every input file", result.stderr)
            self.assertEqual(csv.read_text(encoding="utf-8"), text)
