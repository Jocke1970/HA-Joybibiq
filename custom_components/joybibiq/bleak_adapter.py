"""Standalone Bleak adapter; HA proxy adapter will be added separately."""
from .transport import matches_device

async def discover(timeout=10.0):
    from bleak import BleakScanner
    devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
    return [device for device, adv in devices.values()
            if matches_device(adv.local_name or device.name, adv.service_uuids)]

def client_factory(device):
    from bleak import BleakClient
    return lambda callback: BleakClient(device, disconnected_callback=callback)
