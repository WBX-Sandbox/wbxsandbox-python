"""SDK 0.21: plánovač a webhooky – Trigger (bez sítě – Client.request je nahrazený)."""
import hashlib
import hmac
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wbxsandbox  # noqa: E402
from wbxsandbox import SandboxError, Trigger  # noqa: E402

TID = "trg_0123456789abcdef01234567"
T = {"id": TID, "name": "Morning report", "target": "job", "status": "active", "enabled": True,
     "schedule": {"cron": "0 7 * * 1-5", "timezone": "Europe/Prague"}, "next_runs": ["2026-11-30T06:00:00Z"],
     "webhook": {"enabled": True, "signature": "hmac-sha256", "url_prefix": "https://x/v1/hooks/" + TID + "/"},
     "consecutive_failures": 0, "webhook_url": "https://x/v1/hooks/" + TID + "/tok", "signing_secret": "whsec_s"}


def client():
    return wbxsandbox.Client("https://x", "k")


class TriggerTest(unittest.TestCase):
    def test_create_job(self):
        with mock.patch.object(wbxsandbox.Client, "request", return_value=T) as r:
            t = Trigger.create("Morning report", "python report.py", schedule="0 7 * * 1-5", timezone="Europe/Prague",
                               webhook=True, signed=True, max_cost=0.2, max_cost_per_day="2", env={"K": "v"},
                               save_artifacts=True, timeout_seconds=600, allow=["api.example.com"], url="https://x", api_key="k")
        self.assertEqual(r.call_args.args, ("POST", "/v1/triggers"))
        self.assertEqual(r.call_args.kwargs["body"], {
            "name": "Morning report", "concurrency": "skip", "schedule": {"cron": "0 7 * * 1-5", "timezone": "Europe/Prague"},
            "webhook": {"enabled": True, "signature": "hmac-sha256"}, "max_cost": "0.2", "max_cost_per_day": "2",
            "job": {"command": "python report.py", "timeout_s": 600, "save_artifacts": True, "env": {"K": "v"},
                    "network": {"mode": "allowlist", "allow": ["api.example.com"]}}})
        self.assertEqual((t.id, t.webhook_url, t.signing_secret, t.next_runs[0]), (TID, T["webhook_url"], "whsec_s", "2026-11-30T06:00:00Z"))
        with self.assertRaises(ValueError):
            Trigger.create("x", "y", schedule="@daily", max_cost="1", idempotency_key="k", url="https://x", api_key="k")
        with self.assertRaises(ValueError):
            Trigger.create("x", schedule="@daily", url="https://x", api_key="k")

    def test_create_sandbox(self):
        with mock.patch.object(wbxsandbox.Client, "request", return_value=dict(T, target="sandbox")) as r:
            Trigger.create("Agent", "python agent.py", webhook=True, sandbox="my-agent", cwd="/home/user", timeout_seconds=120,
                           url="https://x", api_key="k")
        self.assertEqual(r.call_args.kwargs["body"], {"name": "Agent", "concurrency": "skip", "webhook": {"enabled": True, "signature": "none"},
                                                      "sandbox": {"name": "my-agent", "command": "python agent.py", "cwd": "/home/user", "timeout_s": 120}})
        with self.assertRaises(ValueError):
            Trigger.create("Agent", "x", webhook=True, sandbox="a", env={"A": "1"}, url="https://x", api_key="k")

    def test_list_get_update_run(self):
        with mock.patch.object(wbxsandbox.Client, "request", return_value={"triggers": [T], "limits": {"max_triggers": 10, "min_interval_minutes": 5}}):
            self.assertEqual([t.id for t in Trigger.list(url="https://x", api_key="k")], [TID])
            self.assertEqual(Trigger.limits(url="https://x", api_key="k")["max_triggers"], 10)
        t = Trigger._from(T, client())
        with mock.patch.object(wbxsandbox.Client, "request", return_value=dict(T, status="paused", enabled=False)) as r:
            t.pause()
        self.assertEqual((r.call_args.args, r.call_args.kwargs["body"]), (("PATCH", "/v1/triggers/" + TID), {"enabled": False}))
        self.assertEqual((t.status, t.enabled), ("paused", False))
        with mock.patch.object(wbxsandbox.Client, "request", return_value=T) as r:
            t.update(schedule=None, name="New")
        self.assertEqual(r.call_args.kwargs["body"], {"schedule": None, "name": "New"})
        with mock.patch.object(wbxsandbox.Client, "request", return_value={"id": "run_1", "status": "running", "job_id": "job_x"}) as r:
            self.assertEqual(t.run()["job_id"], "job_x")
        self.assertEqual(r.call_args.args, ("POST", "/v1/triggers/" + TID + "/run"))
        with mock.patch.object(wbxsandbox.Client, "request", return_value={"runs": [{"id": "run_1"}]}) as r:
            self.assertEqual(t.runs(), [{"id": "run_1"}])
        with mock.patch.object(wbxsandbox.Client, "request", return_value=dict(T, webhook_url="https://x/new", signing_secret="whsec_n")):
            self.assertEqual(t.rotate_secret().webhook_url, "https://x/new")
        with mock.patch.object(wbxsandbox.Client, "request", side_effect=SandboxError(404, "trigger not found")):
            t.delete()  # už pryč – bez chyby

    def test_sign(self):
        body = b'{"ref":"main"}'
        want = "sha256=" + hmac.new(b"whsec_s", body, hashlib.sha256).hexdigest()
        self.assertEqual(Trigger.sign("whsec_s", body), want)
        self.assertEqual(Trigger.sign("whsec_s", body.decode()), want)
        self.assertIn("Trigger", wbxsandbox.__all__)


if __name__ == "__main__":
    unittest.main()
