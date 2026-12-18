# HA-Joybibiq

Experimental read-only local Bluetooth integration for Home Assistant. First beta candidate; physical HA testing pending.

## Installation

Add this repository as a custom HACS integration after a beta release is published. Restart HA and add Joybibiq via discovery or manual Bluetooth address. Enable active connections on ESPHome proxies if used.

## Dashboard

After adding the integration, register `/joybibiq/joybibiq-card.js` as a JavaScript module in dashboard resources. See [card configuration](docs/card.md). Resource registration is manual.

## Svenska

Experimentell lokal Bluetooth-integration för Joybibiq. Första betan är avsedd för praktiska tester. Batteriprocent, timer och styrkommandon är inte verifierade.

Development: dev → CI → beta → verification → main.
