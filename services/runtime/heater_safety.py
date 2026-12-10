"""Heater safety policy shared by the AVR bridge and the simulator."""

import math
import os


# Heater safety policy shared by the hardware bridge and the simulator.
# Liquid water cannot get meaningfully hotter than its boiling point, so a
# tank sensor above the cutoff while a heater is enabled indicates a dry or
# nearly dry tank (or a failed sensor). Either way the heater must stop.
DEFAULT_HEATER_CUTOFF_C = 105.0
HEATER_TANK_SENSORS = {"mash_heater": "tempMashC", "boil_heater": "tempBoilC"}


def heater_cutoff_c():
    """Return the over-temperature cutoff from BREWIE_HEATER_CUTOFF_C."""
    raw = os.environ.get("BREWIE_HEATER_CUTOFF_C", "")
    try:
        value = float(raw) if raw.strip() else DEFAULT_HEATER_CUTOFF_C
    except ValueError:
        value = DEFAULT_HEATER_CUTOFF_C
    # Never accept a cutoff that is unsafe or below normal mash temperatures.
    if not math.isfinite(value) or not 80.0 <= value <= 110.0:
        value = DEFAULT_HEATER_CUTOFF_C
    return value


def minimum_boil_volume_l():
    """Return the optional boil-heater minimum volume (0 disables the check).

    The B20 load cell reports a boil-tank volume relative to the last level
    reset, and no mash-tank level at all, so this check is opt-in until it has
    been validated on a real machine.
    """
    raw = os.environ.get("BREWIE_MIN_BOIL_VOLUME_L", "")
    try:
        value = float(raw) if raw.strip() else 0.0
    except ValueError:
        return 0.0
    return value if math.isfinite(value) and value > 0 else 0.0


def check_heater_request(device_id, target_c, sensors, cutoff_c=None, minimum_boil_l=None):
    """Return an error message when enabling a heater would be unsafe."""
    if target_c == 0:
        return None
    cutoff_c = heater_cutoff_c() if cutoff_c is None else cutoff_c
    minimum_boil_l = minimum_boil_volume_l() if minimum_boil_l is None else minimum_boil_l
    if target_c >= cutoff_c:
        return "Heater target %.1f C must stay below the %.1f C safety cutoff" % (target_c, cutoff_c)
    sensor = HEATER_TANK_SENSORS.get(device_id)
    temperature = sensors.get(sensor) if sensor else None
    if isinstance(temperature, (int, float)) and temperature >= cutoff_c:
        return "%s refused: tank reads %.1f C, at or above the %.1f C safety cutoff" % (
            device_id, temperature, cutoff_c)
    if device_id == "boil_heater" and minimum_boil_l > 0:
        volume = sensors.get("boilVolumeL", 0.0)
        if not isinstance(volume, (int, float)) or volume < minimum_boil_l:
            return "boil_heater refused: boil tank reads %.1f L, below the %.1f L minimum" % (
                volume if isinstance(volume, (int, float)) else 0.0, minimum_boil_l)
    return None


def heater_overtemperature(heaters, sensors, cutoff_c=None):
    """Return the heaters that are enabled while their tank exceeds the cutoff."""
    cutoff_c = heater_cutoff_c() if cutoff_c is None else cutoff_c
    tripped = []
    for device_id, sensor in HEATER_TANK_SENSORS.items():
        heater = heaters.get(device_id, {})
        enabled = heater.get("targetC") is not None or bool(heater.get("output"))
        temperature = sensors.get(sensor)
        if enabled and isinstance(temperature, (int, float)) and temperature >= cutoff_c:
            tripped.append((device_id, temperature))
    return tripped
