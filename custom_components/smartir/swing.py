"""Swing strategies for SmartIR climate devices.

A codebook describes swing with a ``swing`` object whose ``type`` selects
the strategy:

* no ``swing`` object: no swing support (``NoSwing``);
* ``{"type": "absolute", "modes": [...]}``: the vane position is part of
  every state command, ``commands[mode][fan][swing][temperature]``
  (``AbsoluteSwing``);
* ``{"type": "toggle", "command": "...", "powerOnMode": "off"}``: a
  separate command flips the vane each time it is sent and the state
  commands do not include the vane, ``commands[mode][fan][temperature]``
  (``ToggleSwing``).

The older top-level ``"swingModes": [...]`` is still accepted as a short
form of ``{"type": "absolute", "modes": [...]}``.
"""

# Same values as homeassistant.components.climate.const.SWING_OFF/SWING_ON.
SWING_OFF = "off"
SWING_ON = "on"


class NoSwing:
    """Codebook without swing support."""

    modes = None
    current = None

    def restore(self, mode, unit_is_on):
        """Restore the swing mode saved by Home Assistant."""

    def select(self, mode):
        """Store the swing mode requested by the user."""

    def payloads(self, commands, hvac_mode, fan_mode, temperature):
        """Return the commands to send, in order, for the current state."""
        return [commands[hvac_mode][fan_mode][temperature]]

    def sent(self):
        """Called after every payload has been sent successfully."""

    def powered_off(self):
        """Called when the unit has been switched off."""

    def powered_on_externally(self):
        """Called when the unit was switched on without SmartIR."""


class AbsoluteSwing(NoSwing):
    """The vane position is part of every state command."""

    def __init__(self, modes):
        self.modes = modes
        self.current = modes[0]

    def restore(self, mode, unit_is_on):
        if mode in self.modes:
            self.current = mode

    def select(self, mode):
        self.current = mode

    def payloads(self, commands, hvac_mode, fan_mode, temperature):
        return [commands[hvac_mode][fan_mode][self.current][temperature]]


class ToggleSwing(NoSwing):
    """A stateless command flips the vane each time it is sent.

    The device never reports the vane position, so SmartIR tracks two values:
    ``current``, the mode requested by the user, and ``_device``, the mode
    the vane is believed to be in. The toggle is sent only when they differ.

    With ``power_on_mode`` set, the device restarts with the vane in that
    position every time it is switched on, so each power cycle brings the two
    values back in sync. Without it, the device keeps the vane position
    across power cycles.
    """

    modes = [SWING_OFF, SWING_ON]

    def __init__(self, command, power_on_mode=None):
        self._command = command
        self._power_on_mode = power_on_mode
        self.current = power_on_mode or SWING_OFF
        self._device = self.current

    def restore(self, mode, unit_is_on):
        if mode in self.modes:
            self.current = mode
            # While off, a device that resets the vane will restart from
            # power_on_mode; otherwise the vane is where it was left.
            if unit_is_on or self._power_on_mode is None:
                self._device = mode
            else:
                self._device = self._power_on_mode

    def select(self, mode):
        self.current = mode

    def payloads(self, commands, hvac_mode, fan_mode, temperature):
        payloads = [commands[hvac_mode][fan_mode][temperature]]
        if self.current != self._device:
            payloads.append(self._command)
        return payloads

    def sent(self):
        self._device = self.current

    def powered_off(self):
        if self._power_on_mode is not None:
            self._device = self._power_on_mode

    def powered_on_externally(self):
        # SmartIR sent nothing: show what the device is actually doing.
        self.current = self._device


def create_swing_strategy(device_data):
    """Pick the swing strategy described by the codebook.

    Raises ValueError if the swing description is invalid.
    """
    swing = device_data.get("swing")
    legacy_modes = device_data.get("swingModes")

    if swing is not None and legacy_modes is not None:
        raise ValueError("use either swing or swingModes, not both")

    if swing is None:
        if legacy_modes:
            return AbsoluteSwing(legacy_modes)
        return NoSwing()

    swing_type = swing.get("type")

    if swing_type == "absolute":
        modes = swing.get("modes")
        if not modes:
            raise ValueError("swing type 'absolute' requires a non-empty modes list")
        return AbsoluteSwing(modes)

    if swing_type == "toggle":
        command = swing.get("command")
        if not command:
            raise ValueError("swing type 'toggle' requires a command")
        power_on_mode = swing.get("powerOnMode")
        if power_on_mode is not None and power_on_mode not in ToggleSwing.modes:
            raise ValueError(
                f"swing powerOnMode must be one of {ToggleSwing.modes}")
        return ToggleSwing(command, power_on_mode)

    raise ValueError(f"unknown swing type: {swing_type!r}")
