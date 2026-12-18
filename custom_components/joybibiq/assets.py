"""Register bundled card at a stable HTTP path."""
from pathlib import Path
from homeassistant.components.http import StaticPathConfig

CARD_URL = "/joybibiq/joybibiq-card.js"

async def async_register_card(hass):
    if hass.data.get("joybibiq_card_registered"):
        return
    path = Path(__file__).parent / "www" / "joybibiq-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(path), False)])
    hass.data["joybibiq_card_registered"] = True
