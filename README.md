# OpenGate for Home Assistant

[![Home Assistant Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5?logo=home-assistant)](https://next.home-assistant.io/integrations/marketplace/)

Custom Home Assistant integration for [OpenGate](https://opengate.io) cellular and parking gate openers, powered by the [`pyopengate`](https://github.com/bentekkie/pyopengate) Python client library.

## Features

- **UI Setup (No YAML Required):** Sign in via one-time SMS verification code or paste an existing `uqid` token. Includes automatic re-authentication if a session expires.
- **Gate Open Buttons (`button`):** Automatically creates an `Open <Gate Name>` button entity for every gate across your OpenGate addresses.
- **Subscription & Activity Diagnostics (`sensor`, `binary_sensor`):** Tracks subscription active status, days remaining, and—for address managers—the latest gate call timestamp and recent callers.
- **Actions / Services:**
  - `opengate.open_gate` — Trigger a gate by ID with optional coordinates override.
  - `opengate.open_parking_lot` — Open a nearby OpenGate parking lot barrier using coordinates.
  - `opengate.refresh_cache` — Reset OpenGate's server-side address cache and refresh entities.
  - `opengate.get_call_history` — Fetch recent call history for a managed gate (returns response data).
  - `opengate.add_authorized_customer` / `opengate.remove_authorized_customer` — Manage authorized phone numbers on managed gates.
- **Events:** Fires `opengate_gate_called` whenever a gate button is pressed.
- **Diagnostics:** Built-in redacted diagnostics download (redacts `uqid` and phone numbers).

## Installation via Home Assistant Marketplace

This repository is structured for Home Assistant's built-in **Marketplace** ([documentation](https://next.home-assistant.io/integrations/marketplace/)).

1. In Home Assistant, open **Settings > Marketplace**.
2. In the upper-right corner, select **Add from link**.
3. Enter this repository URL:
   ```text
   https://github.com/bentekkie/ha-opengate
   ```
4. Select **Add**, open **OpenGate** from the list, and select **Install**.
5. Home Assistant installs `custom_components/opengate` (and automatically installs `pyopengate==0.1.0` from PyPI) and launches the integration setup flow immediately.

> **Note:** If you haven't published `pyopengate` to PyPI yet, publish `pyopengate` first (or install `pyopengate` locally) so Home Assistant can resolve the `requirements` entry in `manifest.json`.

## Configuration

1. Go to **Settings > Devices & services > Add integration** (or continue directly after Marketplace installation) and select **OpenGate**.
2. Choose either:
   - **Sign in with SMS verification code** — Enter your country calling code (default `972`) and phone number, then enter the OTP code received via SMS.
   - **Sign in with an existing uqid token** — Paste an existing OpenGate `uqid` token.
3. Optional: Click **Configure** on the OpenGate integration entry to customize:
   - **Polling interval** (60–3600 seconds, default 300s)
   - **Send gate coordinates when distance limit is enabled** (default on)
   - **Poll recent call history for managed gates** (default on)

## Example Automation

```yaml
alias: Open parking gate when arriving home
triggers:
  - trigger: zone
    entity_id: person.ben
    zone: zone.home
    event: enter
actions:
  - action: button.press
    target:
      entity_id: button.main_address_open_parking_gate
```

## License

MIT
