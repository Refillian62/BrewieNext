"""Device pairing: codes, tokens, revocation and API enforcement."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import editor_backend
from editor_backend import app
from pairing import MAX_CODE_ATTEMPTS, PairingError, PairingManager

LAN = {"REMOTE_ADDR": "192.168.1.50"}
UI = {"Host": "192.168.1.26:8081", "Origin": "http://192.168.1.26:8080"}


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class PairingManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "pairings.json"
        self.clock = FakeClock()
        self.manager = PairingManager(self.path, clock=self.clock)

    def tearDown(self):
        self.temp.cleanup()

    def pair(self, label="iPad"):
        started = self.manager.start(label)
        code = self.manager.pending()["code"]
        return self.manager.complete(started["request_id"], code)

    def test_code_is_six_digits_and_pairing_returns_a_token(self):
        started = self.manager.start("Laptop")
        pending = self.manager.pending()
        self.assertRegex(pending["code"], r"^\d{6}$")
        self.assertEqual(pending["label"], "Laptop")
        result = self.manager.complete(started["request_id"], pending["code"])
        self.assertGreater(len(result["token"]), 30)
        self.assertEqual(self.manager.verify(result["token"])["label"], "Laptop")
        self.assertIsNone(self.manager.pending())

    def test_token_is_stored_only_as_a_hash(self):
        token = self.pair()["token"]
        stored = self.path.read_text(encoding="utf-8")
        self.assertNotIn(token, stored)
        self.assertEqual(len(json.loads(stored)["devices"]), 1)

    def test_tokens_survive_a_restart(self):
        token = self.pair()["token"]
        reloaded = PairingManager(self.path, clock=self.clock)
        self.assertIsNotNone(reloaded.verify(token))

    def test_wrong_code_is_refused_and_request_ends_after_max_attempts(self):
        started = self.manager.start("x")
        for _ in range(MAX_CODE_ATTEMPTS - 1):
            with self.assertRaises(PairingError):
                self.manager.complete(started["request_id"], "not-it")
        with self.assertRaisesRegex(PairingError, "Too many"):
            self.manager.complete(started["request_id"], "not-it")
        self.assertIsNone(self.manager.pending())

    def test_code_expires(self):
        started = self.manager.start("x")
        code = self.manager.pending()["code"]
        self.clock.now += 121
        with self.assertRaises(PairingError):
            self.manager.complete(started["request_id"], code)

    def test_unknown_request_id_is_refused(self):
        self.manager.start("x")
        code = self.manager.pending()["code"]
        with self.assertRaises(PairingError):
            self.manager.complete("other", code)

    def test_revoke_one_and_all(self):
        first = self.pair("A")
        second = self.pair("B")
        self.assertTrue(self.manager.revoke(first["device"]["id"]))
        self.assertIsNone(self.manager.verify(first["token"]))
        self.assertIsNotNone(self.manager.verify(second["token"]))
        self.manager.revoke_all()
        self.assertIsNone(self.manager.verify(second["token"]))

    def test_device_can_forget_itself(self):
        token = self.pair()["token"]
        self.assertTrue(self.manager.revoke_token(token))
        self.assertIsNone(self.manager.verify(token))

    def test_empty_or_unknown_token_is_not_verified(self):
        self.assertIsNone(self.manager.verify(""))
        self.assertIsNone(self.manager.verify("guess"))
        self.assertIsNone(self.manager.verify(None))


class PairingApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.manager = PairingManager(Path(self.temp.name) / "pairings.json")
        patcher = patch.object(editor_backend, "PAIRING", self.manager)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.temp.cleanup)
        self.client = app.test_client()

    def lan_post(self, path, json_body=None, token=None):
        headers = dict(UI)
        if token:
            headers["X-Brewie-Token"] = token
        return self.client.post(path, json=json_body or {}, headers=headers, environ_base=LAN)

    def pair_over_api(self):
        started = self.lan_post("/api/pairing/start", {"label": "iPad"})
        self.assertEqual(started.status_code, 202)
        pending = self.client.get("/api/pairing/pending").get_json()["data"]  # touchscreen
        done = self.lan_post("/api/pairing/complete", {
            "request_id": started.get_json()["data"]["request_id"], "code": pending["code"]})
        self.assertEqual(done.status_code, 200)
        return done.get_json()["data"]["token"]

    def test_unpaired_lan_browser_cannot_change_anything(self):
        response = self.lan_post("/api/ui-state", {"selection": {}})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["code"], "pairing_required")

    def test_paired_lan_browser_can_change(self):
        token = self.pair_over_api()
        self.assertEqual(self.lan_post("/api/ui-state", {"selection": {}}, token).status_code, 200)

    def test_wrong_token_is_refused(self):
        self.pair_over_api()
        self.assertEqual(self.lan_post("/api/ui-state", {"selection": {}}, "guess").status_code, 401)

    def test_touchscreen_needs_no_pairing(self):
        self.assertEqual(self.client.post("/api/ui-state", json={"selection": {}}).status_code, 200)

    def test_code_is_only_visible_on_the_touchscreen(self):
        self.lan_post("/api/pairing/start", {"label": "iPad"})
        response = self.client.get("/api/pairing/pending", headers=UI, environ_base=LAN)
        self.assertEqual(response.status_code, 403)

    def test_device_management_is_touchscreen_only(self):
        token = self.pair_over_api()
        self.assertEqual(self.client.get(
            "/api/pairing/devices", headers=UI, environ_base=LAN).status_code, 403)
        self.assertEqual(self.client.delete(
            "/api/pairing/devices", headers={**UI, "X-Brewie-Token": token},
            environ_base=LAN).status_code, 403)
        devices = self.client.get("/api/pairing/devices").get_json()["data"]
        self.assertEqual(self.client.delete(f"/api/pairing/devices/{devices[0]['id']}").status_code, 200)
        self.assertEqual(self.lan_post("/api/ui-state", {"selection": {}}, token).status_code, 401)

    def test_rapid_restart_of_pairing_is_throttled(self):
        self.assertEqual(self.lan_post("/api/pairing/start").status_code, 202)
        self.assertEqual(self.lan_post("/api/pairing/start").status_code, 429)

    def test_status_reports_pairing_state(self):
        status = self.client.get("/api/pairing/status", headers=UI, environ_base=LAN).get_json()["data"]
        self.assertTrue(status["required"])
        self.assertFalse(status["paired"])
        token = self.pair_over_api()
        status = self.client.get("/api/pairing/status", headers={**UI, "X-Brewie-Token": token},
                                 environ_base=LAN).get_json()["data"]
        self.assertTrue(status["paired"])

    def test_paired_browser_can_forget_itself(self):
        token = self.pair_over_api()
        self.assertEqual(self.lan_post("/api/pairing/forget", token=token).status_code, 200)
        self.assertEqual(self.lan_post("/api/ui-state", {"selection": {}}, token).status_code, 401)

    def test_pairing_does_not_bypass_the_origin_check(self):
        token = self.pair_over_api()
        response = self.client.post("/api/ui-state", json={"selection": {}}, headers={
            "Host": "192.168.1.26:8081", "Origin": "http://evil.example", "X-Brewie-Token": token},
            environ_base=LAN)
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
