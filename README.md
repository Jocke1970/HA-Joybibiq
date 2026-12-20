# HA-Joybibiq

<img src="custom_components/joybibiq/brand/icon.png" alt="JOYBIBIQ" width="112">

Experimental local Bluetooth integration for Home Assistant. Beta releases are for practical HA testing; reconnection and proxy failover still require physical verification.

## Branding

The original JOYBIBIQ artwork is supplied as local brand icons for Home Assistant 2026.3+ and as the Premium Card header icon. The artwork is retained in [its original form](docs/assets/joybibiq-original.webp); only the display copies are resized. JOYBIBIQ branding identifies the compatible device/app; HA-Joybibiq is an independent integration. HACS may still display a placeholder depending on its branding support.

## Installation

Add this repository as a custom HACS integration after a beta release is published. Restart HA and add Joybibiq via discovery or manual Bluetooth address. Enable active connections on ESPHome proxies if used.

## Batteries and probe status

The dock and probe 1 expose separate battery status (full/half/low/alarm) and probe connectivity flags. Optional diagnostic entities retain raw bytes and decoded values. Probe 2 entities exist but are disabled by default until verified on a two-probe device. No voltage or battery percentage is inferred. See [protocol notes](docs/protocol.md).

## Experimental controls

Enable the target number or sound switch manually in the entity registry to test writes. No commands are sent automatically. See [control safeguards](docs/home-assistant.md).

## Dashboard

After adding the integration, register `/joybibiq/joybibiq-card.js` as a JavaScript module in dashboard resources. See [card configuration](docs/card.md). Resource registration is manual.

## Svenska

Experimentell lokal Bluetooth-integration för Joybibiq. Betaversionerna är avsedda för praktiska tester; återanslutning och proxyväxling återstår att verifiera. Batteristatus avkodas enligt JOYBIBIQ 7.6.6; spänning och batteriprocent uppskattas inte. Måltemperatur och ljud kan testas via frivilliga, avstängda styrentiteter. Måltemperatur och ljud är praktiskt bekräftade på den testade dockan, men inte på andra modeller.

Development: dev → CI → beta → verification → main.

