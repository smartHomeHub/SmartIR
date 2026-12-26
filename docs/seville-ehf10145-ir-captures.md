# Seville Classics EHF10145 tower fan remote captures

| Item | Value |
| --- | --- |
| Fan | Seville Classics DC Breeze Tower Fan, model EHF10145 |
| Retail item | Costco Australia 258690 |
| Original remote | EHF10266R |
| Capture and replay | Home Assistant Broadlink integration, IR |
| Format | Broadlink IR packets encoded as Base64 |

All six buttons were captured from the original remote and checked individually on the physical EHF10145 by replaying the saved Broadlink commands from Home Assistant.

## Captures

```json
{
  "power": "JgAEASgOKA0OKSgOKA4NKA0pKA4NKA4pDSkNAAEEKQ0oDg0pKA0oDg0pDSkoDg0pDSgOKA0AAQUoDicODSkoDygNDSkNKSgNDSkNKQ0pDgABAygOKQ0OKCgOKA4NKA0pKQ4NKA0pDSkNAAEEKA4oDg0oKA4oDw0pDSgoDg0pDSgNKQ0AAQUoDSgPDSkoDicODSkNKScODSoNKQ0oDQABBSgNKA4NKSgNKA4NKg0oKA4NKQ0oDigNAAEFKA0oDg0qKA0oDg0pDSgoDg0pDSkNKQ0AAQQoDigODSknDigODSkNKSgODSkNKA0pDQABBCgOKA4NKCgPKA4NKA4oKA4NKA4oDSoNAA0F",
  "speed": "JgDCACcOKA4NKCgOKA4NKg0oDSkNKQ0oDSko6SgOKA4NKSgOKA4NKA0pDSkNKA0qDSkn6igOKA0NKSgOJw4NKQ0pDigNKQ0oDigo6icOKA4NKCkOKA4NKA0pDSkNKA0pDikn6SgPJw4NKSgNKA4NKQ0oDSoNKQ0oDSko6SgOKA0OKCgOKQ0NKQ0pDSgNKQ0pDSgp6SgOKA4NKSgOJw4NKQ0pDSgNKg0pDSgo6igNKA4NKSgNKA4NKg0oDSkNKQ0oDSkoAA0F",
  "mode": "JgAEASkNKA4NKSgNKA4NKQ0oDygNKQ0oKA4NAAEFKA0oDg0pJw4pDg0oDigNKQ0oDigoDg4AAQMoDikNDSkoDigNDSkNKQ0oDikNKSgNDQABBSgOJw4NKSgNKA4NKg0oDigNKQ0oKA4NAAEFKA0oDg0qJw4oDg0oDSkNKQ0oDikoDg0AAQQoDigODSgoDigODSgNKg0oDigNKSgNDQABBSgOJw4NKSkNKA4NKQ0oDigNKQ0oKQ4NAAEEKA4oDg0pJw4oDg0oDSkOKQ0oDSkoDg0AAQQoDigNDigoDikNDigNKQ0oDSkNKSgODQABBCgNKQ4NKSgNKA4NKQ0oDSkOKQ0oKA4NAA0F",
  "timer": "JgDQACgOJw8NKSgOKA0oDg0pDSgNKigOKA0NAAEFKA4oDQ0pKA4oDSgPDSkNKA0pKA4oDQ0AAQUoDigNDikoDigOJw4NKQ0pDSgpDigODQABAykOKA0OKCgOKA0oDg0qDSgNKSgOKA0NAAEFKA4oDQ0pKA8oDSgODSkNKA0pKA4pDQ0AAQQoDigODSkoDSgOKA4NKA0qDSkoDSgODQABBScOKA4NKScOKA8oDQ0pDSkNKCgOKA4NAAEEKA4oDg4oKA4oDSgODSkNKA0qKA4nDg0ADQU=",
  "oscillation": "JgDCACgOKA0OKCgOKQ4nDg0pDSkNKA0pKA4o6SgOKQ0NKSgOJw4oDg0oDikNKQ0pJw4o6igNKA4NKSgOKA4oDg0oDSkNKQ0oKQ4o6CkOKA4NKCgOKA4nDg0qDSgOKA0pKA0o6igOKA0NKSkOKA0oDg0pDSgNKQ0qJw4o6SkNKA4NKScOKA4oDg0pDSkNKA4oKA4o6SgOKA4NKSgOKA4nDg0pDSkNKA0qKA4n6igOKA0NKSgOKA0oDw0pDSgNKQ0pKA0oAA0F",
  "night_light": "JgDQACgOKA4NKSgOKA0OKCgODSgPKA0pDSgOAAEEKA4oDQ4oKA4oDg4oKA4NKA0pDSkNKA4AAQQoDigODSkoDSgODSkoDQ4pDSkNKA0pDQABBCgOKA4NKCgOKQ4NKCgODSkNKA0pDSoNAAEDKA8nDg0pKA4nDg0pKA0PKA0pDSgNKQ0AAQQoDigODSgoDygODSgoDg0pDSgNKQ4pDQABAykOKA0NKSgOJw4NKSkNDigNKQ0oDigNAAEFKA0oDg0pKQ4oDQ0pKA4NKA0pDSoNKA4ADQU="
}
```

Each key names the physical remote button. The actions are power toggle, speed step, breeze mode cycle, timer step, oscillation toggle, and night-light button. The labels describe the verified button replay. Discrete target values, timer reset behavior, and compatibility with other Seville models have not been validated.

## Replay in Home Assistant

In **Developer tools → Actions**, use the example below. Replace the example entity ID with your Broadlink remote. For another button, replace the Base64 payload with its value above and keep the `b64:` prefix.

```yaml
action: remote.send_command
target:
  entity_id: remote.broadlink
data:
  command: "b64:JgAEASgOKA0OKSgOKA4NKA0pKA4NKA4pDSkNAAEEKQ0oDg0pKA0oDg0pDSkoDg0pDSgOKA0AAQUoDicODSkoDygNDSkNKSgNDSkNKQ0pDgABAygOKQ0OKCgOKA4NKA0pKQ4NKA0pDSkNAAEEKA4oDg0oKA4oDw0pDSgoDg0pDSgNKQ0AAQUoDSgPDSkoDicODSkNKScODSoNKQ0oDQABBSgNKA4NKSgNKA4NKg0oKA4NKQ0oDigNAAEFKA0oDg0qKA0oDg0pDSgoDg0pDSkNKQ0AAQQoDigODSknDigODSkNKSgODSkNKA0pDQABBCgOKA4NKCgPKA4NKA4oKA4NKA4oDSoNAA0F"
  num_repeats: 1
```

Place the Broadlink close to the fan with a clear path to its IR receiver for the first test. Test one button at a time and observe the fan itself.

## SmartIR Fan compatibility

The current SmartIR Fan platform selects an off command or a command for the requested speed, with a separate oscillation branch. This remote provides button-level behavior, including a power toggle and relative speed changes. The captures do not establish a safe mapping for discrete power or percentage-based speed. Accordingly, this reference does not assign a SmartIR device code or add an entry to the supported fan table.

The saved packets contain repeated short frames. No absolute speed or timer controls have been demonstrated. A future implementation could expose momentary button actions, or use discrete state commands if those are independently discovered and verified.

- [Product identification](https://www.costco.com.au/Home-Kitchen/Heating-Cooling/Fans/Seville-DC-Breeze-Tower-Fan-EHF10145/p/258690)
- [Home Assistant Broadlink actions](https://www.home-assistant.io/integrations/broadlink/#sending-a-base64-code)
