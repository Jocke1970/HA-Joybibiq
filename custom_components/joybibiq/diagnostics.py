"""Privacy-conscious config entry diagnostics."""
async def async_get_config_entry_diagnostics(hass, entry):
    transport, _ = entry.runtime_data
    s = transport.state
    return {
        "connected": s.connected,
        "probe_available": transport.probe_available,
        "probe2_available": transport.probe2_available,
        "base_available": transport.base_available,
        "valid_frames": s.valid_frames,
        "invalid_frames": s.invalid_frames,
        "checksum_errors": s.checksum_errors,
        "connection_attempts": s.connection_attempts,
        "sessions": s.sessions,
        "last_error": s.last_error,
        "last_failure_phase": s.last_failure_phase,
        "phase": s.phase,
        "retry_delay_seconds": s.retry_delay,
        "bluetooth": transport.factory.diagnostics(),
        "probe_unknown": s.probe.unknown.hex() if s.probe else None,
        "probe2_payload": s.probe2.unknown.hex() if s.probe2 else None,
        "dock_battery_status": s.base.battery_status if transport.base_available else None,
        "probe_battery_status": s.probe.battery_status if transport.probe_available and s.probe.received else None,
        "probe2_battery_status": s.probe2.battery_status if transport.probe2_available and s.probe2.received else None,
        "base_payload": s.base.raw_payload.hex() if s.base else None,
    }

