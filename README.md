# Pentair IntelliVibe — Home Assistant integration

Control **Pentair IntelliVibe** lights in Home Assistant. Each zone you've enabled
in the Pentair Home app shows up as a `light` entity (on/off, brightness, RGB),
grouped under its controller device.

Cloud-based (there is no local/LAN control path for IntelliVibe). Built on the
[`pyintellivibe`](https://github.com/nitzan/pyintellivibe) library, which handles
the Pentair cloud API; auth is via [`pypentair`](https://github.com/natekspencer/pypentair).

> **Status:** the underlying library is confirmed working against real hardware
> (discovery, read, on/off + brightness + colour). This integration compiles and
> lints clean but has **not yet been validated inside a running Home Assistant** —
> treat the first install as a test.

## Requirements

- Home Assistant 2024.12 or newer.
- A Pentair Home account with at least one IntelliVibe (CLW1) controller.
- The `pyintellivibe` library available in HA's Python environment. It's listed in
  `manifest.json` requirements, so once it's published to PyPI, HA installs it
  automatically. Until then, install it manually into HA's environment (e.g.
  `pip install pyintellivibe`, or from a local checkout/wheel).

## Install

### HACS (custom repository)

1. HACS → ⋮ → **Custom repositories** → add this repo's URL, category **Integration**.
2. Install **Pentair IntelliVibe**, then restart Home Assistant.

### Manual

Copy `custom_components/intellivibe/` into your HA `config/custom_components/` and
restart.

## Configure

**Settings → Devices & Services → Add Integration → Pentair IntelliVibe**, then
sign in with your Pentair Home email and password. Only your enabled zones appear,
with the names you gave them.

## Notes

- Polls the cloud every 60 s (kept conservative to avoid Cognito throttling).
- Writes take a few seconds to propagate; the integration refreshes shortly after a
  command.
- Effects (`color_show`) and schedules are modelled in the library but not yet
  exposed as entities here.

## License

MIT
