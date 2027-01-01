# Fi Collar for Home Assistant

This integration shows the battery, charging state, last connection and lost mode of your Fi collars in Home Assistant. [Example automations](#automations) send a notification when a collar needs attention.

> [!NOTE]
> Fi has no public API. This integration uses the same API as the Fi app, which can change without notice.

## Installation

You need Home Assistant 2026.12 or later, and a GitHub account connected to the Marketplace.

1. Open this repository in the Marketplace with the button below, or choose **Add from link** in the Marketplace and enter `https://github.com/edepree/ha-fi`.
2. Install it.
3. Go to **Settings** > **Devices & Services**, add **Fi Collar**, and sign in with your Fi account.

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=edepree&repository=ha-fi&category=integration)

Restart Home Assistant after each update.

## Entities

Each pet with a collar is a device with these entities:

| Entity | Value |
|---|---|
| Battery | percent |
| Charging | on while the collar charges; unknown if the collar does not report this |
| Last connection | when the collar last connected to Fi |
| Lost mode | on while lost dog mode is on |

A new collar appears at the next poll. All entities are unavailable while Fi cannot be reached.

## Polling Interval

The integration checks Fi every 15 minutes. To change this, select **Configure** on the integration and enter 1 to 30 minutes.

Changes on the collar show up at the next poll, so a lost mode alert can be up to one interval late.

## Automations

The integration does not send notifications. These examples do, through Home Assistant's [ntfy integration](https://www.home-assistant.io/integrations/ntfy/):

| Example | Sends |
|---|---|
| [`battery_low.yaml`](examples/battery_low.yaml) | when the battery is low, with reminders during the day |
| [`collar_offline.yaml`](examples/collar_offline.yaml) | when a collar has not connected for a while, only during the day |
| [`lost_mode.yaml`](examples/lost_mode.yaml) | when lost mode turns on, at any hour |

To use one:

1. Create an automation, open its menu, choose **Edit in YAML**, and paste the file.
2. Replace `rex` and `Rex` with your pet's name, and `notify.phone` with your ntfy entity.

## Limitations

- If Fi rejects the password, polling stops until you enter the new one. Each restart of Home Assistant tries the old password once.
- A collar that Fi no longer returns stays unavailable until you delete its device. To get a deleted collar back, reload the integration.

## Troubleshooting

If collars are missing or unavailable, open the integration's menu and choose **Download diagnostics**. The file has Fi's last response, with names, IDs and Wi-Fi networks removed. Check the file before you share it.

## Development

You need [uv](https://docs.astral.sh/uv/) and [just](https://github.com/casey/just#installation).

```bash
uv sync
just check     # what CI runs
just upgrade   # move the tests to the newest Home Assistant release
```

Before you upgrade Home Assistant, run `just upgrade` and `just check`, then commit `uv.lock`.

To release, change `version` in [`manifest.json`](custom_components/fi_collar/manifest.json) and push to `main`. CI runs the checks and creates the GitHub release.
