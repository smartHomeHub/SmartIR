# Codebook JSON format

A codebook describes a device and the commands that SmartIR sends to its controller.
The format depends on the platform and controller. This page documents the current
format; SmartIR does not automatically validate files against a JSON Schema.

Repository files belong in `codes/<platform>/<device_code>.json`, where the platform
is `climate`, `fan`, `media_player` or `light`. The same positive integer is used
as `device_code` in the Home Assistant configuration. A local file belongs in
`custom_components/smartir/codes/<platform>/<device_code>.json`.

SmartIR downloads a missing local file from the repository. It does not refresh an
existing local codebook automatically. To apply a codebook correction, back up
your local file, replace the affected file with the updated repository copy and
restart Home Assistant. Preserve any changes you made for your own device.

## Fields shared by all platforms

| Field | Type | Meaning |
| --- | --- | --- |
| `manufacturer` | string | Device manufacturer. |
| `supportedModels` | array of strings | Tested AC, appliance or remote models. |
| `supportedController` | string | Controller name from the table below; case matters. |
| `commandsEncoding` | string | Encoding accepted by that controller; case matters. |
| `commands` | object | Commands arranged as described for each platform below. |

These fields are read directly by the platform and must be present. YAML options
such as `controller_data`, `power_sensor`, `name` and `delay` belong in the Home
Assistant configuration, not in this JSON object.

## Controllers and command values

| `supportedController` | Accepted `commandsEncoding` | Command value |
| --- | --- | --- |
| `Broadlink` | `Base64`, `Hex`, `Pronto` | Encoded string; a list of encoded strings is also supported. |
| `Xiaomi` | `Pronto`, `Raw` | String in the format expected by the Xiaomi controller. |
| `MQTT` | `Raw` | Payload string published unchanged to the configured MQTT topic. |
| `LOOKin` | `Pronto`, `Raw` | Command string accepted by the LOOKin HTTP endpoint. |
| `ESPHome` | `Raw` | A JSON string containing an array of signed integer pulse durations. |

`Raw` is controller-specific. Changing `supportedController` or
`commandsEncoding` does not convert an IR capture into another format.
For example, an ESPHome command value can look like
`"[9000, -4500, 560, -560]"`: the outer quotes are required because SmartIR
decodes the string before calling the ESPHome action. This short sequence
illustrates the representation; it is not a usable appliance command.

For Broadlink, store the Base64 payload without a `b64:` prefix; SmartIR adds
that prefix when it calls `remote.send_command`. A sequence of packets can be
stored as a list at the same place where one command string would normally go.
The configured `delay` is passed to Broadlink for the sequence. Do not assume
that other controllers accept this list representation.

**All command values in the examples below are placeholders. Replace them with
complete, tested captures before using a file.**

## Climate

Climate codebooks additionally require:

| Field | Type | Meaning |
| --- | --- | --- |
| `minTemperature`, `maxTemperature` | numbers | Minimum and maximum selectable temperatures. |
| `precision` | number | Temperature step, for example `1` or `0.5`. |
| `operationModes` | array of strings | Supported HA modes: `heat`, `cool`, `heat_cool`, `auto`, `dry`, `fan_only`, as appropriate. |
| `fanModes` | array of strings | Fan settings available for this device. |
| `swingModes` | array of strings, optional | Swing settings; omit if unsupported. |

`auto` is optional: list the modes your device actually supports.
Use `fan_only`, not `fan`, for fan-only operation. SmartIR adds the `off`
mode itself and reads its command from `commands.off`.

Without swing settings, the lookup is
`commands[operation_mode][fan_mode][temperature]`. With a nonempty
`swingModes` list, it is
`commands[operation_mode][fan_mode][swing_mode][temperature]`.
Names must match their lists exactly. Temperature keys are strings such as
`"16"` or `"16.5"`, without unnecessary trailing zeroes.

The current platform exposes one shared set of fan and swing settings across
modes. Every selectable combination and temperature needs an entry, including
for fan-only or dry operation. If a mode only permits one physical fan setting,
use a tested valid fallback capture for the other selectable entries, and
document that limitation. Do not remove those entries while the shared
selectors can still request them.

Temperature values and keys must use the same units as the Home Assistant
installation. The current format has no separate temperature-unit field or
automatic Celsius/Fahrenheit codebook conversion.

This small structural example has two modes, one fan setting and two temperatures:

```json
{
  "manufacturer": "Example",
  "supportedModels": ["Example AC remote"],
  "supportedController": "Broadlink",
  "commandsEncoding": "Base64",
  "minTemperature": 16,
  "maxTemperature": 17,
  "precision": 1,
  "operationModes": ["cool", "fan_only"],
  "fanModes": ["low"],
  "commands": {
    "off": "REPLACE_WITH_CAPTURED_OFF",
    "cool": {
      "low": {
        "16": "REPLACE_WITH_CAPTURED_COOL_LOW_16",
        "17": "REPLACE_WITH_CAPTURED_COOL_LOW_17"
      }
    },
    "fan_only": {
      "low": {
        "16": "REPLACE_WITH_CAPTURED_FAN_ONLY_LOW",
        "17": "REPLACE_WITH_CAPTURED_FAN_ONLY_LOW"
      }
    }
  }
}
```

In this example, the same fan-only capture is repeated because the appliance
does not use a temperature for that mode, while SmartIR still looks up a
temperature key. An optional top-level `commands.on` is sent before operating
commands; add it only if appropriate for the device.

See [climate configuration and available codebooks](CLIMATE.md).

## Fan

Fan codebooks require a `speed` array, ordered from lowest to highest speed.
For a fan without direction control, use `commands.default[speed]` and
`commands.off`:

```json
{
  "manufacturer": "Example",
  "supportedModels": ["Example fan"],
  "supportedController": "Broadlink",
  "commandsEncoding": "Base64",
  "speed": ["low", "high"],
  "commands": {
    "off": "REPLACE_WITH_CAPTURED_OFF",
    "default": {
      "low": "REPLACE_WITH_CAPTURED_LOW",
      "high": "REPLACE_WITH_CAPTURED_HIGH"
    }
  }
}
```

For direction control, supply both `commands.forward[speed]` and
`commands.reverse[speed]` instead of `default`. An optional
`commands.oscillate` provides the fan's oscillation command.

See [fan configuration and available codebooks](FAN.md).

## Media player

Media-player capabilities are enabled by the command names present in
`commands`: `on`, `off`, `volumeUp`, `volumeDown`, `mute`,
`nextChannel`, `previousChannel`, and the `sources` object.
`nextChannel` and `previousChannel` use the HA next/previous-track actions.
Omit unsupported optional commands rather than inventing payloads.

```json
{
  "manufacturer": "Example",
  "supportedModels": ["Example TV"],
  "supportedController": "Broadlink",
  "commandsEncoding": "Base64",
  "commands": {
    "on": "REPLACE_WITH_CAPTURED_ON",
    "off": "REPLACE_WITH_CAPTURED_OFF",
    "volumeUp": "REPLACE_WITH_CAPTURED_VOLUME_UP",
    "volumeDown": "REPLACE_WITH_CAPTURED_VOLUME_DOWN",
    "sources": {
      "HDMI1": "REPLACE_WITH_CAPTURED_HDMI1"
    }
  }
}
```

Each source name maps to a command value. Numeric channel selection additionally
uses source entries named `Channel 0` through `Channel 9` for the individual
digit commands.

See [media-player configuration and available codebooks](MEDIA_PLAYER.md).

## Light

Light codebooks require `brightness` and `colorTemperature` arrays. Brightness
values are sorted from low to high on a 1–255 scale; color temperatures are
sorted from low to high in Kelvin. Use an empty array when the corresponding
feature is unsupported. The key is `colorTemperature`, not
`color_temperature`.

Supported command names are `on`, `off`, `brighten`, `dim`, `warmer`,
`colder` and `night`. Brightness and color-temperature controls use relative
commands, not a command table for each absolute level.

```json
{
  "manufacturer": "Example",
  "supportedModels": ["Example dimmable light"],
  "supportedController": "Broadlink",
  "commandsEncoding": "Base64",
  "brightness": [85, 170, 255],
  "colorTemperature": [],
  "commands": {
    "on": "REPLACE_WITH_CAPTURED_ON",
    "off": "REPLACE_WITH_CAPTURED_OFF",
    "brighten": "REPLACE_WITH_CAPTURED_BRIGHTEN",
    "dim": "REPLACE_WITH_CAPTURED_DIM"
  }
}
```

See [light configuration and available codebooks](LIGHT.md).

## Contributing and checking a file

- Submit a complete, tested JSON file through a pull request. Issue attachments
  do not add a codebook to the repository.
- Add or update the matching entry in the platform's Markdown device table,
  using the same numeric code, tested models and controller. Maintainers can
  help choose the appropriate code for a new contribution.
- Include every combination exposed by the file, with valid fallback captures
  where required by the shared climate selectors.
- Use valid JSON: quoted keys and strings, no comments, trailing commas or
  duplicate keys. Check Base64 padding when using that encoding.
- Test the supported operations on the device. Valid JSON and valid encoding
  alone do not prove that the appliance understands a command.

The shared collection does not accept incomplete codebooks or MQTT-specific
codebooks under the current contribution policy. Local MQTT codebooks remain
supported.
