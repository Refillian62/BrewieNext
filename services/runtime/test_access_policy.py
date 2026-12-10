"""Network access policy: Host allow-list, CORS and guarded mutations."""

import os
import unittest
from unittest.mock import patch

from access_policy import host_is_allowed, origin_is_allowed
from editor_backend import app

LAN = {"REMOTE_ADDR": "192.168.1.50"}


class HostPolicyTests(unittest.TestCase):
    def test_local_network_names_are_allowed(self):
        for host in ("localhost", "127.0.0.1", "::1", "192.168.1.26", "brewie",
                     "brewie.local", "brewie.lan", "brewie.home.arpa"):
            self.assertTrue(host_is_allowed(host), host)

    def test_public_dns_names_are_refused(self):
        for host in ("attacker.example", "brewie.example.com", "", None):
            self.assertFalse(host_is_allowed(host), host)

    def test_extra_hosts_can_be_configured(self):
        with patch.dict(os.environ, {"BREWIE_ALLOWED_HOSTS": "brew.mydomain.nl"}):
            self.assertTrue(host_is_allowed("brew.mydomain.nl"))

    def test_origin_must_share_the_request_host(self):
        self.assertTrue(origin_is_allowed("http://192.168.1.26:8080", "192.168.1.26:8081"))
        self.assertTrue(origin_is_allowed("http://localhost:5173", "127.0.0.1:8081"))
        self.assertFalse(origin_is_allowed("http://evil.example", "192.168.1.26:8081"))
        self.assertFalse(origin_is_allowed("http://192.168.1.99:8080", "192.168.1.26:8081"))
        self.assertFalse(origin_is_allowed("", "192.168.1.26:8081"))

    def test_extra_origins_can_be_configured(self):
        with patch.dict(os.environ, {"BREWIE_ALLOWED_ORIGINS": "http://192.168.1.99:5173/"}):
            self.assertTrue(origin_is_allowed("http://192.168.1.99:5173", "192.168.1.26:8081"))


class ApiPolicyTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_dns_rebinding_host_is_refused(self):
        response = self.client.get("/api/health", headers={"Host": "rebind.attacker.example:8081"})
        self.assertEqual(response.status_code, 403)

    def test_lan_read_from_brewie_ip_is_allowed(self):
        response = self.client.get(
            "/api/health", headers={"Host": "192.168.1.26:8081"}, environ_base=LAN)
        self.assertEqual(response.status_code, 200)

    def test_cors_is_reflected_only_for_same_host_origins(self):
        good = self.client.get("/api/health", headers={
            "Host": "192.168.1.26:8081", "Origin": "http://192.168.1.26:8080"})
        self.assertEqual(good.headers.get("Access-Control-Allow-Origin"), "http://192.168.1.26:8080")
        bad = self.client.get("/api/health", headers={
            "Host": "192.168.1.26:8081", "Origin": "http://evil.example"})
        self.assertIsNone(bad.headers.get("Access-Control-Allow-Origin"))

    def test_preflight_from_foreign_origin_is_refused(self):
        response = self.client.options("/api/procedures/anything", headers={
            "Host": "192.168.1.26:8081", "Origin": "http://evil.example",
            "Access-Control-Request-Method": "PUT"})
        self.assertEqual(response.status_code, 403)
        self.assertIsNone(response.headers.get("Access-Control-Allow-Origin"))

    def test_preflight_from_brewie_ui_is_answered(self):
        response = self.client.options("/api/procedures/anything", headers={
            "Host": "192.168.1.26:8081", "Origin": "http://192.168.1.26:8080",
            "Access-Control-Request-Method": "PUT"})
        self.assertEqual(response.status_code, 204)
        self.assertIn("PUT", response.headers["Access-Control-Allow-Methods"])

    def test_procedure_edit_from_foreign_origin_is_refused(self):
        for method in ("post", "put", "patch", "delete"):
            response = getattr(self.client, method)(
                "/api/procedures/mash", json={"description": "x"},
                headers={"Host": "192.168.1.26:8081", "Origin": "http://evil.example"},
                environ_base=LAN)
            self.assertEqual(response.status_code, 403, method)

    def test_recipe_save_from_lan_script_without_origin_is_refused(self):
        response = self.client.put(
            "/api/recipes/test_recipe", json={"name": "x"},
            headers={"Host": "192.168.1.26:8081"}, environ_base=LAN)
        self.assertEqual(response.status_code, 403)

    def test_ui_state_write_from_foreign_origin_is_refused(self):
        response = self.client.post(
            "/api/ui-state", json={"selection": {}},
            headers={"Host": "192.168.1.26:8081", "Origin": "http://evil.example"},
            environ_base=LAN)
        self.assertEqual(response.status_code, 403)

    def test_same_host_ui_passes_origin_check_then_needs_pairing(self):
        response = self.client.post(
            "/api/ui-state", json={"selection": {"node": "mash"}},
            headers={"Host": "192.168.1.26:8081", "Origin": "http://192.168.1.26:8080"},
            environ_base=LAN)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["code"], "pairing_required")


if __name__ == "__main__":
    unittest.main()
