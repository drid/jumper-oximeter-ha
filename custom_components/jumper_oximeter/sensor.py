"""Sensor platform for Jumper Pulse Oximeter."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, PERCENTAGE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import JumperOximeterCoordinator
from .const import DOMAIN


@dataclass(frozen=True, kw_only=True)
class JumperSensorDescription(SensorEntityDescription):
    """Describes a Jumper Oximeter sensor."""

    data_key: str


SENSORS: tuple[JumperSensorDescription, ...] = (
    JumperSensorDescription(
        key="spo2",
        data_key="spo2",
        name="SpO2",
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:water-percent",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    JumperSensorDescription(
        key="bpm",
        data_key="bpm",
        name="Pulse Rate",
        native_unit_of_measurement="bpm",
        icon="mdi:heart-pulse",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    JumperSensorDescription(
        key="pi",
        data_key="pi",
        name="Perfusion Index",
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:pulse",
        state_class=SensorStateClass.MEASUREMENT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Jumper Oximeter sensors."""
    coordinator: JumperOximeterCoordinator = hass.data[DOMAIN][entry.entry_id]
    address: str = entry.data[CONF_ADDRESS]

    async_add_entities(
        JumperOximeterSensor(coordinator, address, description)
        for description in SENSORS
    )


class JumperOximeterSensor(SensorEntity):
    """Representation of a Jumper Oximeter sensor."""

    entity_description: JumperSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: JumperOximeterCoordinator,
        address: str,
        description: JumperSensorDescription,
    ) -> None:
        self.coordinator = coordinator
        self.entity_description = description
        self._attr_unique_id = f"{address}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            connections={(CONNECTION_BLUETOOTH, address)},
            name="Jumper Pulse Oximeter",
            manufacturer="Jumper Medical",
        )

    @property
    def native_value(self) -> float | int | None:
        """Return the current sensor reading."""
        return self.coordinator.data.get(self.entity_description.data_key)

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates."""
        self.async_on_remove(
            self.coordinator.async_add_listener(self._handle_coordinator_update)
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self.async_write_ha_state()
