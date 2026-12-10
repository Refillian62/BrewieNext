"""Heater over-temperature cutoff and optional boil-volume minimum."""

import os
import threading
import time
import unittest
from unittest.mock import patch

from avr_serial import AvrSerialBridge, AvrSerialError
from heater_safety import (
    DEFAULT_HEATER_CUTOFF_C,
    check_heater_request,
    heater_cutoff_c,
    heater_overtemperature,
    minimum_boil_volume_l,
)
from runtime_engine import RuntimeEngineError, SimulatedHAL


class RecordingBridge(AvrSerialBridge):
    def __init__(self):
        super().__init__(enabled=False, safe_start=False)
        self.payloads = []

    def send_payload(self, payload, timeout=0.7, attempts=2):
        self.payloads.append(payload)
        return len(self.payloads)


def status_record(mash_c=20.0, boil_c=20.0, mash_output=0, boil_output=0):
    fields = [
        "-1", "0", "", "", "V15", "0", "0", str(mash_c), str(boil_c), "200",
        "200", "0", "0", "0", "0", "0", "0", str(mash_output), str(boil_output),
        "30", "", "0", "0", "100", "20", "0", "0",
    ]
    return "\t".join(fields).encode()


class PolicyTests(unittest.TestCase):
    def test_default_cutoff_and_invalid_overrides_fall_back(self):
        with patch.dict(os.environ, {"BREWIE_HEATER_CUTOFF_C": ""}):
            self.assertEqual(heater_cutoff_c(), DEFAULT_HEATER_CUTOFF_C)
        for unsafe in ("150", "20", "nan", "abc"):
            with patch.dict(os.environ, {"BREWIE_HEATER_CUTOFF_C": unsafe}):
                self.assertEqual(heater_cutoff_c(), DEFAULT_HEATER_CUTOFF_C, unsafe)
        with patch.dict(os.environ, {"BREWIE_HEATER_CUTOFF_C": "102"}):
            self.assertEqual(heater_cutoff_c(), 102.0)

    def test_boil_minimum_is_disabled_unless_configured(self):
        with patch.dict(os.environ, {"BREWIE_MIN_BOIL_VOLUME_L": ""}):
            self.assertEqual(minimum_boil_volume_l(), 0.0)
        with patch.dict(os.environ, {"BREWIE_MIN_BOIL_VOLUME_L": "-3"}):
            self.assertEqual(minimum_boil_volume_l(), 0.0)
        with patch.dict(os.environ, {"BREWIE_MIN_BOIL_VOLUME_L": "4.5"}):
            self.assertEqual(minimum_boil_volume_l(), 4.5)

    def test_normal_brewing_targets_are_allowed(self):
        sensors = {"tempMashC": 20.0, "tempBoilC": 20.0, "boilVolumeL": 0.0}
        for target in (25, 67, 80, 100):
            self.assertIsNone(check_heater_request("mash_heater", target, sensors, 105, 0))
            self.assertIsNone(check_heater_request("boil_heater", target, sensors, 105, 0))

    def test_switching_off_is_always_allowed(self):
        sensors = {"tempMashC": 130.0, "tempBoilC": 130.0}
        self.assertIsNone(check_heater_request("mash_heater", 0, sensors, 105, 10))

    def test_target_at_or_above_cutoff_is_refused(self):
        self.assertIn("cutoff", check_heater_request("boil_heater", 105, {}, 105, 0))

    def test_hot_tank_refuses_heater(self):
        refusal = check_heater_request("mash_heater", 65, {"tempMashC": 106.0}, 105, 0)
        self.assertIn("mash_heater refused", refusal)

    def test_boil_minimum_volume_applies_only_to_boil_heater(self):
        sensors = {"tempMashC": 20.0, "tempBoilC": 20.0, "boilVolumeL": 2.0}
        self.assertIn("minimum", check_heater_request("boil_heater", 100, sensors, 105, 5))
        self.assertIsNone(check_heater_request("mash_heater", 65, sensors, 105, 5))
        sensors["boilVolumeL"] = 6.0
        self.assertIsNone(check_heater_request("boil_heater", 100, sensors, 105, 5))

    def test_overtemperature_only_counts_enabled_heaters(self):
        heaters = {
            "mash_heater": {"targetC": None, "output": False},
            "boil_heater": {"targetC": 100.0, "output": True},
        }
        sensors = {"tempMashC": 120.0, "tempBoilC": 106.0}
        self.assertEqual(heater_overtemperature(heaters, sensors, 105), [("boil_heater", 106.0)])


class BridgeTests(unittest.TestCase):
    def test_hot_tank_reading_refuses_heater_command(self):
        bridge = RecordingBridge()
        bridge._process_record(status_record(mash_c=107.0))
        with self.assertRaises(AvrSerialError):
            bridge.set_heater_target("mash_heater", 65)
        self.assertNotIn("P150 650", bridge.payloads)

    def test_overtemperature_latches_trip_and_watchdog_closes_outputs(self):
        bridge = RecordingBridge()
        bridge.set_heater_target("mash_heater", 65)
        bridge._process_record(status_record(mash_c=106.0, mash_output=1))
        status = bridge.status()
        self.assertIsNotNone(status["safetyTrip"])
        self.assertIn("possible dry tank", status["lastError"])

        watchdog = threading.Thread(target=bridge._safety_loop, daemon=True)
        watchdog.start()
        deadline = time.time() + 3
        while time.time() < deadline and not bridge.status()["safetyTrip"]["outputs_closed"]:
            time.sleep(0.02)
        bridge._stop.set()
        bridge._safety_event.set()
        watchdog.join(timeout=2)

        self.assertTrue(bridge.status()["safetyTrip"]["outputs_closed"])
        self.assertEqual(bridge.payloads[-3:], ["P150 0", "P151 0", "P999"])

    def test_latched_trip_blocks_heaters_even_after_cooling(self):
        bridge = RecordingBridge()
        bridge.set_heater_target("boil_heater", 100)
        bridge._process_record(status_record(boil_c=106.0, boil_output=1))
        bridge._process_record(status_record(boil_c=60.0))
        with self.assertRaises(AvrSerialError) as raised:
            bridge.set_heater_target("boil_heater", 100)
        self.assertIn("locked", str(raised.exception))

    def test_normal_status_does_not_trip(self):
        bridge = RecordingBridge()
        bridge.set_heater_target("boil_heater", 100)
        bridge._process_record(status_record(boil_c=99.5, boil_output=1))
        self.assertIsNone(bridge.status()["safetyTrip"])


class HealthTests(unittest.TestCase):
    def test_health_reports_cutoff_and_trip_state(self):
        from editor_backend import app
        response = app.test_client().get("/api/health")
        avr = response.get_json()["avr"]
        self.assertIn("safetyTrip", avr)
        self.assertEqual(avr["heaterCutoffC"], heater_cutoff_c())


class SimulationTests(unittest.TestCase):
    def test_simulator_trips_and_locks_heaters_like_hardware(self):
        hal = SimulatedHAL()
        hal.set_heater_target("boil_heater", 100)
        hal.sensors["tempBoilC"] = 106.0
        hal.tick(1.0)
        self.assertIsNotNone(hal.safety_trip)
        self.assertIsNone(hal.heaters["boil_heater"]["targetC"])
        with self.assertRaises(RuntimeEngineError):
            hal.set_heater_target("boil_heater", 100)

    def test_simulator_never_trips_during_normal_heating(self):
        hal = SimulatedHAL()
        hal.set_heater_target("boil_heater", 100)
        for _ in range(3000):
            hal.tick(1.0)
        self.assertIsNone(hal.safety_trip)
        self.assertAlmostEqual(hal.sensors["tempBoilC"], 100.0)


if __name__ == "__main__":
    unittest.main()
