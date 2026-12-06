"""Binary sensor platform for Heizomat Heizocontrol TP20 Modbus."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeizomatConfigEntry
from .coordinator import HeizomatDataUpdateCoordinator
from .decoder import HeizomatData
from .entity import HeizomatEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class HeizomatBinarySensorDescription(BinarySensorEntityDescription):
    """Describe a Heizomat binary sensor."""

    value_fn: Callable[[HeizomatData], bool]
    attrs_fn: Callable[[HeizomatData], dict[str, Any]] | None = None


BINARY_SENSORS: tuple[HeizomatBinarySensorDescription, ...] = (
    HeizomatBinarySensorDescription(
        key="problem",
        translation_key="problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda d: d.has_problem,
        attrs_fn=lambda d: {
            "active_messages": d.all_active_messages,
            "active_registers": (
                ", ".join(d.active_alarm_registers) if d.active_alarm_registers else "keine"
            ),
            "error_count": len(d.errors),
            "fault_count": len(d.faults),
            "warning_count": len(d.warnings) + len(d.ack_warnings),
            "fan_warning_count": len(d.fan_warnings),
        },
    ),
    HeizomatBinarySensorDescription(
        key="error_active",
        translation_key="error_active",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.has_error,
        attrs_fn=lambda d: {"messages": d.errors, "count": len(d.errors)},
    ),
    HeizomatBinarySensorDescription(
        key="fault_active",
        translation_key="fault_active",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.has_fault,
        attrs_fn=lambda d: {"messages": d.faults, "count": len(d.faults)},
    ),
    HeizomatBinarySensorDescription(
        key="warning_active",
        translation_key="warning_active",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.has_warning,
        attrs_fn=lambda d: {
            "messages": [*d.warnings, *d.ack_warnings],
            "count": len(d.warnings) + len(d.ack_warnings),
        },
    ),
    HeizomatBinarySensorDescription(
        key="fan_warning_active",
        translation_key="fan_warning_active",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.has_fan_warning,
        attrs_fn=lambda d: {"messages": d.fan_warnings, "count": len(d.fan_warnings)},
    ),
    HeizomatBinarySensorDescription(
        key="door_switch",
        translation_key="door_switch",
        device_class=BinarySensorDeviceClass.DOOR,
        value_fn=lambda d: d.door_open,
    ),
    HeizomatBinarySensorDescription(
        key="bunker_empty",
        translation_key="bunker_empty",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda d: d.bunker_empty,
    ),
    HeizomatBinarySensorDescription(
        key="buffer_charging",
        translation_key="buffer_charging",
        device_class=BinarySensorDeviceClass.HEAT,
        value_fn=lambda d: d.buffer_charging,
    ),
    HeizomatBinarySensorDescription(
        key="burner_active",
        translation_key="burner_active",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda d: d.burner_active,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeizomatConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Heizomat binary sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        HeizomatBinarySensor(coordinator, entry, description)
        for description in BINARY_SENSORS
    )


class HeizomatBinarySensor(HeizomatEntity, BinarySensorEntity):
    """Representation of a Heizomat TP20 binary sensor."""

    entity_description: HeizomatBinarySensorDescription

    def __init__(
        self,
        coordinator: HeizomatDataUpdateCoordinator,
        entry: HeizomatConfigEntry,
        description: HeizomatBinarySensorDescription,
    ) -> None:
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.coordinator.data is None or self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)
