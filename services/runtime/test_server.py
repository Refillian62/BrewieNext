"""Server selection: Waitress when available, Flask fallback."""

import unittest


class FakeApp:
    def __init__(self):
        self.runs = []

    def run(self, **kwargs):
        self.runs.append(kwargs)


class ServerChoiceTests(unittest.TestCase):
    def setUp(self):
        from server import run_server
        self.run_server = run_server
        self.app = FakeApp()
        self.served = []
        self.logs = []

    def fake_serve(self, app, **kwargs):
        self.served.append(kwargs)

    def start(self, choice, available=True, debug=False):
        return self.run_server(
            self.app, "127.0.0.1", 8081, debug=debug, choice=choice,
            load_waitress=lambda: self.fake_serve if available else None,
            log=self.logs.append,
        )

    def test_auto_uses_waitress_when_installed(self):
        self.assertEqual(self.start("auto"), "waitress")
        self.assertEqual(self.served[0]["port"], 8081)
        self.assertEqual(self.app.runs, [])

    def test_auto_falls_back_to_flask_with_warning(self):
        self.assertEqual(self.start("auto", available=False), "flask")
        self.assertTrue(any("WARNING" in line for line in self.logs))

    def test_explicit_waitress_without_package_stops(self):
        with self.assertRaises(SystemExit):
            self.start("waitress", available=False)

    def test_flask_and_debug_use_flask(self):
        self.assertEqual(self.start("flask"), "flask")
        self.assertEqual(self.start("auto", debug=True), "flask")
        self.assertEqual(self.served, [])

    def test_unknown_choice_is_rejected(self):
        with self.assertRaises(SystemExit):
            self.start("gunicorn")

    def test_waitress_is_installed_in_the_development_environment(self):
        import waitress  # noqa: F401  (pinned in requirements.txt)


if __name__ == "__main__":
    unittest.main()
