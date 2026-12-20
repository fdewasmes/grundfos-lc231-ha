"""One local, strictly read-only GENIbus session per coordinator poll."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.storage import Store

from .const import DOMAIN, CONF_INTERVAL, DEFAULT_INTERVAL
from .decoder import OBJECTS, decode, detect_cycles
from .cycles import CycleTracker

_LOGGER = logging.getLogger(__name__)


async def read_device(hass: HomeAssistant, address: str) -> dict:
    from grundfos_ble.capture import Recorder
    from grundfos_ble.genibus.objects import ObjectRef
    from grundfos_ble.pump import GrundfosPump
    from grundfos_ble.registry.base import ObjectSpec
    from grundfos_ble.transport import BleTransport

    device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
    if device is None:
        raise UpdateFailed("LC231 introuvable par les adaptateurs Bluetooth connectables")
    recorder = Recorder(BleTransport(device, pairing=False))
    payloads = {}
    try:
        await recorder.connect()
        pump = GrundfosPump(recorder)
        recorder.label = "lc231-ha-readonly"
        for key, (obj, sub, kind, version, _) in OBJECTS.items():
            reply = await pump.get_object(ObjectSpec(
                key=key, ref=ObjectRef(obj, sub), type=kind, version=version,
                description="LC231 monitoring, read only",
            ))
            payloads[key] = bytes(reply.data)
            await asyncio.sleep(0.15)
    finally:
        try:
            await asyncio.wait_for(recorder.disconnect(), timeout=12)
        except Exception as exc:
            _LOGGER.debug("BLE disconnect failed: %s", exc)
    return decode(payloads)


class LC231Coordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.address = entry.data[CONF_ADDRESS]
        interval = entry.options.get(CONF_INTERVAL, entry.data.get(CONF_INTERVAL, DEFAULT_INTERVAL))
        super().__init__(hass, _LOGGER, config_entry=entry,
                         name="Grundfos LC231",
                         update_interval=timedelta(seconds=interval),
                         always_update=True)
        self._previous: dict | None = None
        self._previous_time: datetime | None = None
        self._tracker = CycleTracker()
        self._cycle_store = Store(hass, 1, f"{DOMAIN}.{self.address.replace(':', '')}.cycles")
        self._max_gap = max(3 * interval, 300)

    async def async_load_cycle_history(self) -> None:
        try:
            self._tracker.load(await self._cycle_store.async_load())
        except Exception as exc:
            _LOGGER.warning("Historique local des cycles non chargé: %s", exc)

    async def _async_update_data(self) -> dict:
        try:
            async with asyncio.timeout(50):
                data = await read_device(self.hass, self.address)
        except UpdateFailed:
            raise
        except Exception as exc:
            raise UpdateFailed(f"Lecture LC231 impossible ({type(exc).__name__}): {exc}") from exc
        now = datetime.now(timezone.utc)
        data.update(detect_cycles(data, self._previous))
        data["date_mesure"] = now.isoformat()
        gap = (now - self._previous_time).total_seconds() if self._previous_time else None
        data["intervalle_observe_s"] = round(gap, 1) if gap is not None else None
        observed, changed = self._tracker.observe(
            data, self._previous, now.timestamp(), gap, self._max_gap)
        data.update(observed)
        self._previous, self._previous_time = data.copy(), now
        if changed:
            try:
                await self._cycle_store.async_save(self._tracker.history)
            except Exception as exc:
                _LOGGER.warning("Historique local des cycles non sauvegardé: %s", exc)
        return data
