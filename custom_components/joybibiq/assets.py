"""Register bundled card at a stable HTTP path."""
from pathlib import Path
from homeassistant.components.http import StaticPathConfig

CARD_URL = "/joybibiq/joybibiq-card.js"
ICON_URL = "/joybibiq/icon.png"

async def async_register_card(hass):
    if hass.data.get("joybibiq_card_registered"):
        return
    path = Path(__file__).parent / "www" / "joybibiq-card.js"
    icon = Path(__file__).parent / "brand" / "icon.png"
    await hass.http.async_register_static_paths([
        StaticPathConfig(CARD_URL, str(path), False),
        StaticPathConfig(ICON_URL, str(icon), False),
    ])
    hass.data["joybibiq_card_registered"] = True

