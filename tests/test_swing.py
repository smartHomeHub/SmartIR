"""Tests for the swing strategies in custom_components/smartir/swing.py.

swing.py has no Home Assistant imports, so it is loaded directly from its
file and the tests run with the standard library only:

    python3 -m unittest discover -s tests
"""

import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "custom_components" / "smartir" / "swing.py"
_SPEC = importlib.util.spec_from_file_location("smartir_swing", _PATH)
swing = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(swing)

STATE_TREE = {"cool": {"auto": {"24": "COOL-24", "25": "COOL-25"}}}
ABSOLUTE_TREE = {"cool": {"auto": {
    "off": {"24": "COOL-24-OFF"},
    "vertical": {"24": "COOL-24-VERTICAL"},
}}}


def toggle_codebook(power_on_mode="off"):
    swing_data = {"type": "toggle", "command": "TOGGLE"}
    if power_on_mode is not None:
        swing_data["powerOnMode"] = power_on_mode
    return {"swing": swing_data, "commands": dict(STATE_TREE, off="OFF")}


def absolute_codebook():
    return {"swing": {"type": "absolute", "modes": ["off", "vertical"]},
            "commands": dict(ABSOLUTE_TREE, off="OFF")}


def legacy_codebook():
    return {"swingModes": ["off", "vertical"], "commands": dict(ABSOLUTE_TREE, off="OFF")}


class Unit:
    """Drives a strategy the way SmartIRClimate does and simulates the vane."""

    def __init__(self, strategy, codebook, resets_vane=True):
        self.strategy = strategy
        self.commands = codebook["commands"]
        self.resets_vane = resets_vane
        self.vane = "off"
        self.on = False

    def send_state(self, temperature="24", fail_on=None):
        """Send the current state; returns the payloads that reached the unit."""
        sent = []
        for payload in self.strategy.payloads(self.commands, "cool", "auto", temperature):
            if payload == fail_on:
                return sent  # the controller raised: sent() is not called
            sent.append(payload)
            if payload == "TOGGLE":
                if self.on:
                    self.vane = "on" if self.vane == "off" else "off"
            elif not self.on:
                self.on = True
                if self.resets_vane:
                    self.vane = "off"
        self.strategy.sent()
        return sent

    def switch_off(self):
        self.on = False
        self.strategy.powered_off()


class StrategySelectionTest(unittest.TestCase):
    def test_no_swing(self):
        strategy = swing.create_swing_strategy({"commands": {}})
        self.assertIsNone(strategy.modes)
        self.assertEqual(strategy.payloads(STATE_TREE, "cool", "auto", "24"), ["COOL-24"])

    def test_absolute(self):
        strategy = swing.create_swing_strategy(absolute_codebook())
        self.assertIsInstance(strategy, swing.AbsoluteSwing)
        self.assertEqual(strategy.modes, ["off", "vertical"])
        self.assertEqual(strategy.current, "off")

    def test_legacy_swing_modes_are_absolute(self):
        strategy = swing.create_swing_strategy(legacy_codebook())
        self.assertIsInstance(strategy, swing.AbsoluteSwing)
        self.assertEqual(strategy.modes, ["off", "vertical"])

    def test_toggle(self):
        strategy = swing.create_swing_strategy(toggle_codebook())
        self.assertIsInstance(strategy, swing.ToggleSwing)
        self.assertEqual(strategy.modes, ["off", "on"])
        self.assertEqual(strategy.current, "off")

    def test_toggle_power_on_mode_sets_initial_mode(self):
        self.assertEqual(swing.create_swing_strategy(toggle_codebook("on")).current, "on")
        self.assertEqual(swing.create_swing_strategy(toggle_codebook(None)).current, "off")

    def test_invalid_descriptions(self):
        both = legacy_codebook()
        both["swing"] = {"type": "absolute", "modes": ["off"]}
        invalid = [
            both,
            {"swing": {"type": "spin"}},
            {"swing": {"modes": ["off"]}},
            {"swing": {"type": "absolute"}},
            {"swing": {"type": "absolute", "modes": []}},
            {"swing": {"type": "toggle"}},
            {"swing": {"type": "toggle", "command": "T", "powerOnMode": "swing"}},
        ]
        for codebook in invalid:
            with self.subTest(codebook=codebook), self.assertRaises(ValueError):
                swing.create_swing_strategy(codebook)


class AbsoluteSwingTest(unittest.TestCase):
    def test_swing_level_in_tree(self):
        strategy = swing.create_swing_strategy(absolute_codebook())
        strategy.select("vertical")
        self.assertEqual(strategy.payloads(ABSOLUTE_TREE, "cool", "auto", "24"),
                         ["COOL-24-VERTICAL"])

    def test_restore_ignores_unknown_mode(self):
        strategy = swing.create_swing_strategy(absolute_codebook())
        strategy.restore(None, True)
        self.assertEqual(strategy.current, "off")
        strategy.restore("vertical", True)
        self.assertEqual(strategy.current, "vertical")


class ToggleSwingTest(unittest.TestCase):
    def setUp(self):
        codebook = toggle_codebook()
        self.strategy = swing.create_swing_strategy(codebook)
        self.unit = Unit(self.strategy, codebook)
        self.unit.send_state()  # power on

    def test_state_updates_never_toggle(self):
        for temperature in ("25", "24", "25"):
            self.assertEqual(self.unit.send_state(temperature), ["COOL-" + temperature])
        self.assertEqual(self.unit.vane, "off")

    def test_change_sends_one_toggle(self):
        self.strategy.select("on")
        self.assertEqual(self.unit.send_state(), ["COOL-24", "TOGGLE"])
        self.assertEqual(self.unit.vane, "on")
        self.assertEqual(self.unit.send_state("25"), ["COOL-25"])
        self.assertEqual(self.unit.vane, "on")

    def test_same_mode_again_does_not_toggle(self):
        self.strategy.select("off")
        self.assertEqual(self.unit.send_state(), ["COOL-24"])

    def test_swing_kept_across_power_cycle(self):
        self.strategy.select("on")
        self.unit.send_state()
        self.unit.switch_off()
        self.assertEqual(self.unit.send_state(), ["COOL-24", "TOGGLE"])
        self.assertEqual(self.unit.vane, "on")

    def test_select_while_off_is_applied_at_power_on(self):
        self.unit.switch_off()
        self.strategy.select("on")  # climate.py sends nothing while off
        self.assertEqual(self.unit.send_state(), ["COOL-24", "TOGGLE"])
        self.assertEqual(self.unit.vane, "on")

    def test_failed_toggle_is_retried(self):
        self.strategy.select("on")
        self.unit.send_state(fail_on="TOGGLE")
        self.assertEqual(self.unit.vane, "off")
        self.assertEqual(self.unit.send_state(), ["COOL-24", "TOGGLE"])
        self.assertEqual(self.unit.vane, "on")

    def test_restore_while_on(self):
        strategy = swing.create_swing_strategy(toggle_codebook())
        strategy.restore("on", True)
        self.assertEqual(strategy.current, "on")
        self.assertEqual(strategy.payloads(STATE_TREE, "cool", "auto", "24"), ["COOL-24"])

    def test_restore_while_off(self):
        strategy = swing.create_swing_strategy(toggle_codebook())
        strategy.restore("on", False)
        self.assertEqual(strategy.current, "on")
        self.assertEqual(strategy.payloads(STATE_TREE, "cool", "auto", "24"),
                         ["COOL-24", "TOGGLE"])

    def test_restore_ignores_legacy_values(self):
        strategy = swing.create_swing_strategy(toggle_codebook())
        strategy.restore("swing", True)
        self.assertEqual(strategy.current, "off")

    def test_powered_on_externally_shows_power_on_mode(self):
        self.strategy.select("on")
        self.unit.send_state()
        self.strategy.powered_off()  # power sensor reports off
        self.strategy.powered_on_externally()  # original remote switched it on
        self.assertEqual(self.strategy.current, "off")


class ToggleWithoutPowerOnModeTest(unittest.TestCase):
    """Devices that keep the vane position across power cycles."""

    def setUp(self):
        codebook = toggle_codebook(power_on_mode=None)
        self.strategy = swing.create_swing_strategy(codebook)
        self.unit = Unit(self.strategy, codebook, resets_vane=False)
        self.unit.send_state()

    def test_no_toggle_after_power_cycle(self):
        self.strategy.select("on")
        self.unit.send_state()
        self.unit.switch_off()
        self.assertEqual(self.unit.send_state(), ["COOL-24"])
        self.assertEqual(self.unit.vane, "on")

    def test_restore_while_off_keeps_position(self):
        strategy = swing.create_swing_strategy(toggle_codebook(power_on_mode=None))
        strategy.restore("on", False)
        self.assertEqual(strategy.payloads(STATE_TREE, "cool", "auto", "24"), ["COOL-24"])

    def test_powered_on_externally_keeps_position(self):
        self.strategy.select("on")
        self.unit.send_state()
        self.strategy.powered_off()
        self.strategy.powered_on_externally()
        self.assertEqual(self.strategy.current, "on")


if __name__ == "__main__":
    unittest.main()
