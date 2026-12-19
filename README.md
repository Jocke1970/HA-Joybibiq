# HA-Joybibiq

Experimental read-only local Bluetooth integration for Home Assistant. Beta releases are for practical HA testing; reconnection and proxy failover still require physical verification.

## Installation

Add this repository as a custom HACS integration after a beta release is published. Restart HA and add Joybibiq via discovery or manual Bluetooth address. Enable active connections on ESPHome proxies if used.

## Batteries and probe status

The dock and probe 1 expose separate battery status (full/half/low/alarm) and probe connectivity flags. Optional diagnostic entities retain raw bytes and decoded values. Probe 2 entities exist but are disabled by default until verified on a two-probe device. Estimated voltage is disabled by default; no percentage is inferred. See [protocol notes](docs/protocol.md).

## Dashboard

After adding the integration, register `/joybibiq/joybibiq-card.js` as a JavaScript module in dashboard resources. See [card configuration](docs/card.md). Resource registration is manual.

## Svenska

Experimentell lokal Bluetooth-integration för Joybibiq. Betaversionerna är avsedda för praktiska tester; återanslutning och proxyväxling återstår att verifiera. Batteristatus avkodas enligt JOYBIBIQ 7.6.6; uppskattad spänning är valfri diagnostik. Batteriprocent och styrkommandon är inte verifierade.

Development: dev → CI → beta → verification → main.

