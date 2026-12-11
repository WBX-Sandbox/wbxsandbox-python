"""SDK 0.24: tajné klíče (secrets) – jména u sandboxu, úlohy, dávky a spouštěče, list_secrets (bez sítě)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wbxsandbox  # noqa: E402

SB = {"id": "sb_x", "template": "base", "state": "running", "info": {}}


class SecretsTest(unittest.TestCase):
    def test_sandbox_create_sends_names(self):
        with mock.patch.object(wbxsandbox.Client, "request", return_value=SB) as r:
            wbxsandbox.Sandbox.create(secrets=("GITHUB_TOKEN",), url="https://x", api_key="k")
        self.assertEqual(r.call_args.kwargs["body"]["secrets"], ["GITHUB_TOKEN"])
        with mock.patch.object(wbxsandbox.Client, "request", return_value=SB) as r:
            wbxsandbox.Sandbox.create(url="https://x", api_key="k")
        self.assertNotIn("secrets", r.call_args.kwargs["body"])

    def test_job_batch_and_trigger(self):
        with mock.patch.object(wbxsandbox.Client, "request", return_value={"id": "job_x", "status": "queued"}) as r:
            wbxsandbox.run_job("echo hi", secrets=["OPENAI_API_KEY"], url="https://x", api_key="k")
        self.assertEqual(r.call_args.kwargs["body"]["secrets"], ["OPENAI_API_KEY"])
        self.assertEqual(wbxsandbox.job_body("x", secrets=["A_KEY"])["secrets"], ["A_KEY"])
        self.assertNotIn("secrets", wbxsandbox.job_body("x"))
        with mock.patch.object(wbxsandbox.Client, "request", return_value={"id": "trg_0123456789abcdef01234567", "name": "n"}) as r:
            wbxsandbox.Trigger.create("n", "python r.py", schedule="@daily", max_cost=1, secrets=["A_KEY"], url="https://x", api_key="k")
        self.assertEqual(r.call_args.kwargs["body"]["job"]["secrets"], ["A_KEY"])

    def test_list_secrets(self):
        data = {"secrets": [{"name": "A_KEY", "allowed": True, "env": "$A_KEY"}], "enabled": True}
        with mock.patch.object(wbxsandbox.Client, "request", return_value=data) as r:
            out = wbxsandbox.list_secrets(url="https://x", api_key="k")
        self.assertEqual(r.call_args.args, ("GET", "/v1/secrets"))
        self.assertEqual(out[0]["name"], "A_KEY")


if __name__ == "__main__":
    unittest.main()
