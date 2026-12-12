import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

class CliV2(unittest.TestCase):
    def test_cli_json_and_no_overwrite(self):
        sample=Path(__file__).resolve().parents[1]/"examples"/"assessment.json"
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"input.json"
            path.write_bytes(sample.read_bytes())
            cmd=[sys.executable,"-m","pramaan","assess",str(path)]
            result=subprocess.run(cmd,check=True,text=True,capture_output=True)
            self.assertEqual(json.loads(result.stdout)["schema_version"],2)
            result=subprocess.run(cmd+["-o",str(path)],capture_output=True)
            self.assertEqual(result.returncode,2)
            self.assertEqual(path.read_bytes(),sample.read_bytes())
            output=path.with_name("out.json")
            subprocess.run(cmd+["-o",str(output)],check=True)
            self.assertEqual(json.loads(output.read_text())["schema_version"],2)
