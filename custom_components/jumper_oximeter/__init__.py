"""The Jumper Pulse Oximeter integration."""
from __future__ import annotations

import asyncio
import logging
from typing import Callable

from bleak import BleakClient
from bleak_retry_connector import establish_connection

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN, NOTIFY_CHAR_UUID, PACKET_VITALS

_LOGGER = logging.getLogger(__name__)
PLATFORMS: list[Platform] = [Platform.SENSOR]
RECONNECT_INTERVAL = 5


def _empty_data() -> dict[str, float | int]:
    return {"spo2": None, "bpm": None, "pi": None}


class JumperOximeterCoordinator:
    """Manages BLE connection and real-time notifications for the oximeter."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.address: str = entry.data[CONF_ADDRESS]
        self.data: dict[str, float | int] = _empty_data()
        self._listeners: list[Callable[[], None]] = []
        self._client: BleakClient | None = None
        self._connect_lock = asyncio.Lock()
        self._connect_task: asyncio.Task | None = None
        self._watch_task: asyncio.Task | None = None
        self._shutdown = False

    def start(self) -> None:
        """Start background reconnect watcher."""
        if self._watch_task is None or self._watch_task.done():
            self._watch_task = self.entry.async_create_background_task(
                self.hass,
                self._async_watch_loop(),
                "jumper_oximeter_watch",
            )

    def async_add_listener(self, update_callback: Callable[[], None]) -> Callable[[], None]:
        """Register a sensor entity callback."""
        self._listeners.append(update_callback)

        def remove_listener() -> None:
            if update_callback in self._listeners:
                self._listeners.remove(update_callback)

        return remove_listener

    def _notify_listeners(self) -> None:
        for listener in self._listeners:
            listener()

    def _schedule_connect(self, device) -> None:
        if self._shutdown:
            return
        if self._client and self._client.is_connected:
            return
        if self._connect_task and not self._connect_task.done():
            return
        self._connect_task = self.hass.async_create_task(
            self._async_connect_and_listen(device)
        )

    async def _async_watch_loop(self) -> None:
        """Fallback reconnect loop in case BLE change events don't refire."""
        while not self._shutdown:
            if self._client is None or not self._client.is_connected:
                ble_device = bluetooth.async_ble_device_from_address(
                    self.hass, self.address, connectable=True
                )
                if ble_device:
                    self._schedule_connect(ble_device)
            await asyncio.sleep(RECONNECT_INTERVAL)

    @callback
    def _handle_ble_advertisement(
        self,
        service_info: bluetooth.BluetoothServiceInfoBleak,
        change: bluetooth.BluetoothChange,
    ) -> None:
        """Triggered whenever HA sees the oximeter advertising."""
        self._schedule_connect(service_info.device)

    async def _async_connect_and_listen(self, device) -> None:
        """Establish connection and subscribe to vitals notifications."""
        if self._connect_lock.locked():
            return

        async with self._connect_lock:
            if self._shutdown or (self._client and self._client.is_connected):
                return

            client: BleakClient | None = None
            try:
                _LOGGER.debug("Connecting to Jumper Oximeter at %s", self.address)
                client = await establish_connection(
                    BleakClient,
                    device,
                    self.address,
                    disconnected_callback=self._on_disconnect,
                )
                self._client = client
                await client.start_notify(NOTIFY_CHAR_UUID, self._on_notification)
                _LOGGER.info("Connected and listening to Jumper Oximeter (%s)", self.address)
            except Exception as err:
                _LOGGER.debug("Failed to connect to Jumper Oximeter %s: %s", self.address, err)
                if client and client.is_connected:
                    try:
                        await client.disconnect()
                    except Exception:
                        pass
                self._client = None

    def _on_disconnect(self, client: BleakClient) -> None:
        """Reset readings when the oximeter powers off."""
        if self._client is not None and client is not self._client:
            return
        _LOGGER.debug("Jumper Oximeter %s disconnected", self.address)
        self._client = None
        self.data = _empty_data()
        self.hass.loop.call_soon_threadsafe(self._notify_listeners)

    def _on_notification(self, _sender: int, raw: bytearray) -> None:
        """Decode 4-byte 0x81 vitals packets."""
        if len(raw) == 4 and raw[0] == PACKET_VITALS:
            bpm = raw[1]
            spo2 = raw[2]
            raw_pi = raw[3]

            self.data["bpm"] = bpm if 0 < bpm < 250 else None
            self.data["spo2"] = spo2 if 0 < spo2 <= 100 else None
            self.data["pi"] = round(raw_pi / 10.0, 1) if 0 < raw_pi < 0xFF else None

            self.hass.loop.call_soon_threadsafe(self._notify_listeners)

    async def async_stop(self) -> None:
        """Disconnect cleanly on unload."""
        self._shutdown = True
        for task in (self._watch_task, self._connect_task):
            if task and not task.done():
                task.cancel()
        if self._client and self._client.is_connected:
            await self._client.disconnect()
        self._client = None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Jumper Pulse Oximeter from a config entry."""
    address: str = entry.data[CONF_ADDRESS]
    coordinator = JumperOximeterCoordinator(hass, entry)

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    entry.async_on_unload(
        bluetooth.async_register_callback(
            hass,
            coordinator._handle_ble_advertisement,
            {"address": address, "connectable": True},
            bluetooth.BluetoothScanningMode.ACTIVE,
        )
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator: JumperOximeterCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_stop()
    return unload_ok
