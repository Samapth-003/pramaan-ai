import importlib.util
import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

@skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("httpx"),"Install the api extra.")
class ServiceTests(TestCase):
    def test_permissions_and_resource_limits(self):
        from pramaan.api import create_app
        from fastapi.testclient import TestClient
        with patch.dict(os.environ,{"PRAMAAN_API_KEY":""}):
            with self.assertRaises(RuntimeError):
                create_app()
        with patch.dict(os.environ,{"PRAMAAN_API_KEY":"a"*40}):
            client = TestClient(create_app())
        url = "/v2/verify"
        self.assertEqual(client.get("/v2/capabilities").status_code,401)
        client.headers["Authorization"] = "Bearer "+"a"*40
        self.assertEqual(client.get("/v2/capabilities").status_code,200)
        self.assertEqual(client.post(url,content="x").status_code,415)
        self.assertEqual(client.post(url,json={"secret":"x"*300000}).status_code,413)
        self.assertEqual(client.post(url,json=[]).status_code,422)
        self.assertEqual(client.post(url,json={"cmd":"forbidden"}).status_code,422)
        self.assertEqual(client.post("/v2/other",json={}).status_code,404)
        payload = json.loads((Path(__file__).resolve().parents[1]/"examples/assessment.json").read_text())
        response = client.post(url,json=payload)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["schema_version"],2)
        self.assertIn("X-Request-ID",response.headers)
