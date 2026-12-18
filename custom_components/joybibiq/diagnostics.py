"""Privacy-conscious config entry diagnostics."""
async def async_get_config_entry_diagnostics(hass, entry):
    transport, _ = entry.runtime_data
    s = transport.state
    return {
        "connected": s.connected,
        "probe_available": transport.probe_available,
        "base_available": transport.base_available,
        "valid_frames": s.valid_frames,
        "invalid_frames": s.invalid_frames,
        "connection_attempts": s.connection_attempts,
        "sessions": s.sessions,
        "last_error": s.last_error,
        "probe_unknown": s.probe.unknown.hex() if s.probe else None,
        "base_payload": s.base.raw_payload.hex() if s.base else None,
    }
