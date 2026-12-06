"""Sensor platform for Heizomat Heizocontrol TP20 Modbus."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeizomatConfigEntry
from .const import (
    BUFFER_MODE_MAP,
    BUFFER_STATE_MAP,
    OPERATING_MODE_MAP,
    OPERATING_STATE_MAP,
    PARTICLE_MODE_MAP,
    UNKNOWN_ENUM_STATE,
)
from .coordinator import HeizomatDataUpdateCoordinator
from .decoder import HeizomatData, decode_numeric
from .entity import HeizomatEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class HeizomatNumericSensorDescription(SensorEntityDescription):
    """Describe a numeric TP20 holding register sensor."""

    register: int
    fallback_register: int | None = None
    scale: float = 1.0
    fallback_scale: float = 1.0
    signed: bool = False
    temp_sentinel: bool = False
    enabled_fn: Callable[[HeizomatData], bool] | None = None


@dataclass(frozen=True, kw_only=True)
class HeizomatEnumSensorDescription(SensorEntityDescription):
    """Describe a value-coded enum TP20 holding register sensor."""

    register: int
    value_map: dict[int, str]
    enabled_fn: Callable[[HeizomatData], bool] | None = None
    attrs_fn: Callable[[HeizomatData, int | None], dict[str, Any]] | None = None


@dataclass(frozen=True, kw_only=True)
class HeizomatDiagnosticTextDescription(SensorEntityDescription):
    """Describe a decoded diagnostic text list sensor."""

    messages_fn: Callable[[HeizomatData], list[str]]


def _is_probe_connected(
    data: HeizomatData, primary: int, scale: float, fallback: int | None = None
) -> bool:
    if primary in data.raw:
        return decode_numeric(data.raw[primary], scale=scale, temp_sentinel=True) is not None
    if fallback is not None and fallback in data.raw:
        return decode_numeric(data.raw[fallback], scale=1.0, temp_sentinel=True) is not None
    return False


def _is_buffer_enabled(idx: int) -> Callable[[HeizomatData], bool]:
    primary = 251 + idx
    fallback = 51 + idx

    def _check(data: HeizomatData) -> bool:
        if idx > data.buffer_sensor_count:
            return False
        return _is_probe_connected(data, primary, 0.1, fallback)

    return _check


def _is_particle_enabled(data: HeizomatData) -> bool:
    return (
        data.raw.get(100, 0) > 0
        or data.raw.get(102, 0) > 0
        or data.raw.get(103, 0) > 0
    )


def _format_messages_state(messages: list[str]) -> str:
    if not messages:
        return "none"
    joined = ", ".join(messages)
    return joined if len(joined) <= 255 else f"{joined[:252]}..."


NUMERIC_SENSORS: tuple[HeizomatNumericSensorDescription, ...] = (
    HeizomatNumericSensorDescription(
        key="boiler_temperature",
        translation_key="boiler_temperature",
        register=211,
        fallback_register=11,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HeizomatNumericSensorDescription(
        key="boiler_setpoint",
        translation_key="boiler_setpoint",
        register=40,
        scale=1.0,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    HeizomatNumericSensorDescription(
        key="boiler_power",
        translation_key="boiler_power",
        register=10,
        scale=1.0,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    HeizomatNumericSensorDescription(
        key="flue_gas_temperature",
        translation_key="flue_gas_temperature",
        register=212,
        fallback_register=12,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HeizomatNumericSensorDescription(
        key="return_temperature",
        translation_key="return_temperature",
        register=213,
        fallback_register=13,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 213, 0.1, 13),
    ),
    HeizomatNumericSensorDescription(
        key="return_mixer_temperature",
        translation_key="return_mixer_temperature",
        register=214,
        fallback_register=14,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 214, 0.1, 14),
    ),
    HeizomatNumericSensorDescription(
        key="residual_oxygen",
        translation_key="residual_oxygen",
        register=215,
        fallback_register=15,
        scale=0.1,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HeizomatNumericSensorDescription(
        key="draft_pressure",
        translation_key="draft_pressure",
        register=222,
        fallback_register=22,
        scale=0.1,
        signed=True,
        device_class=SensorDeviceClass.PRESSURE,
        native_unit_of_measurement=UnitOfPressure.PA,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HeizomatNumericSensorDescription(
        key="primary_fan_1",
        translation_key="primary_fan_1",
        register=16,
        scale=1.0,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    HeizomatNumericSensorDescription(
        key="primary_fan_2",
        translation_key="primary_fan_2",
        register=17,
        scale=1.0,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        enabled_fn=lambda d: 17 in d.raw and d.raw[17] > 0,
    ),
    HeizomatNumericSensorDescription(
        key="secondary_fan_1",
        translation_key="secondary_fan_1",
        register=19,
        scale=1.0,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    HeizomatNumericSensorDescription(
        key="exhaust_fan_1",
        translation_key="exhaust_fan_1",
        register=21,
        scale=1.0,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    HeizomatNumericSensorDescription(
        key="exhaust_fan_2",
        translation_key="exhaust_fan_2",
        register=29,
        scale=1.0,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        enabled_fn=lambda d: 29 in d.raw,
    ),
    HeizomatNumericSensorDescription(
        key="feed_cycle_time",
        translation_key="feed_cycle_time",
        register=223,
        fallback_register=23,
        scale=0.1,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HeizomatNumericSensorDescription(
        key="feed_pause_time",
        translation_key="feed_pause_time",
        register=224,
        fallback_register=24,
        scale=0.1,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HeizomatNumericSensorDescription(
        key="boiler_pump",
        translation_key="boiler_pump",
        register=50,
        scale=1.0,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    HeizomatNumericSensorDescription(
        key="buffer_sensor_count",
        translation_key="buffer_sensor_count",
        register=51,
        scale=1.0,
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
    ),
    *(
        HeizomatNumericSensorDescription(
            key=f"buffer_temperature_{idx}",
            translation_key=f"buffer_temperature_{idx}",
            register=251 + idx,
            fallback_register=51 + idx,
            scale=0.1,
            signed=True,
            temp_sentinel=True,
            device_class=SensorDeviceClass.TEMPERATURE,
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
            enabled_fn=_is_buffer_enabled(idx),
        )
        for idx in range(1, 9)
    ),
    HeizomatNumericSensorDescription(
        key="buffer_charge_level",
        translation_key="buffer_charge_level",
        register=265,
        fallback_register=65,
        scale=0.1,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    HeizomatNumericSensorDescription(
        key="outside_temperature",
        translation_key="outside_temperature",
        register=70,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 70, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="outside_temperature_average",
        translation_key="outside_temperature_average",
        register=71,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 71, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="heating_circuit_1_flow_temperature",
        translation_key="heating_circuit_1_flow_temperature",
        register=72,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 72, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="heating_circuit_2_flow_temperature",
        translation_key="heating_circuit_2_flow_temperature",
        register=73,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 73, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="heating_circuit_3_flow_temperature",
        translation_key="heating_circuit_3_flow_temperature",
        register=74,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 74, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="dhw_temperature",
        translation_key="dhw_temperature",
        register=78,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 78, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="solar_collector_temperature",
        translation_key="solar_collector_temperature",
        register=81,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 81, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="solar_storage_temperature",
        translation_key="solar_storage_temperature",
        register=82,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 82, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="solar_return_temperature",
        translation_key="solar_return_temperature",
        register=83,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 83, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="solar_flow_temperature",
        translation_key="solar_flow_temperature",
        register=84,
        scale=0.1,
        signed=True,
        temp_sentinel=True,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=lambda d: _is_probe_connected(d, 84, 0.1),
    ),
    HeizomatNumericSensorDescription(
        key="particle_separator_voltage_setpoint",
        translation_key="particle_separator_voltage_setpoint",
        register=101,
        scale=0.1,
        native_unit_of_measurement="kV",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=_is_particle_enabled,
    ),
    HeizomatNumericSensorDescription(
        key="particle_separator_voltage",
        translation_key="particle_separator_voltage",
        register=102,
        scale=0.1,
        native_unit_of_measurement="kV",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        enabled_fn=_is_particle_enabled,
    ),
    HeizomatNumericSensorDescription(
        key="particle_separator_current",
        translation_key="particle_separator_current",
        register=103,
        scale=0.01,
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.MILLIAMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        enabled_fn=_is_particle_enabled,
    ),
    HeizomatNumericSensorDescription(
        key="operating_state_code",
        translation_key="operating_state_code",
        register=9,
        scale=1.0,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=0,
    ),
)


ENUM_SENSORS: tuple[HeizomatEnumSensorDescription, ...] = (
    HeizomatEnumSensorDescription(
        key="operating_mode",
        translation_key="operating_mode",
        register=8,
        value_map=OPERATING_MODE_MAP,
        device_class=SensorDeviceClass.ENUM,
        options=[*OPERATING_MODE_MAP.values(), UNKNOWN_ENUM_STATE],
    ),
    HeizomatEnumSensorDescription(
        key="operating_state",
        translation_key="operating_state",
        register=9,
        value_map=OPERATING_STATE_MAP,
        device_class=SensorDeviceClass.ENUM,
        options=[*OPERATING_STATE_MAP.values(), UNKNOWN_ENUM_STATE],
        attrs_fn=lambda data, raw_code: {
            "raw_code": raw_code,
            "burner_active": data.burner_active,
        },
    ),
    HeizomatEnumSensorDescription(
        key="buffer_mode",
        translation_key="buffer_mode",
        register=61,
        value_map=BUFFER_MODE_MAP,
        device_class=SensorDeviceClass.ENUM,
        options=[*BUFFER_MODE_MAP.values(), UNKNOWN_ENUM_STATE],
    ),
    HeizomatEnumSensorDescription(
        key="buffer_state",
        translation_key="buffer_state",
        register=63,
        value_map=BUFFER_STATE_MAP,
        device_class=SensorDeviceClass.ENUM,
        options=[*BUFFER_STATE_MAP.values(), UNKNOWN_ENUM_STATE],
    ),
    HeizomatEnumSensorDescription(
        key="particle_separator_mode",
        translation_key="particle_separator_mode",
        register=100,
        value_map=PARTICLE_MODE_MAP,
        device_class=SensorDeviceClass.ENUM,
        options=[*PARTICLE_MODE_MAP.values(), UNKNOWN_ENUM_STATE],
        enabled_fn=_is_particle_enabled,
    ),
)


DIAGNOSTIC_TEXT_SENSORS: tuple[HeizomatDiagnosticTextDescription, ...] = (
    HeizomatDiagnosticTextDescription(
        key="active_errors",
        translation_key="active_errors",
        entity_category=EntityCategory.DIAGNOSTIC,
        messages_fn=lambda d: d.errors,
    ),
    HeizomatDiagnosticTextDescription(
        key="active_faults",
        translation_key="active_faults",
        entity_category=EntityCategory.DIAGNOSTIC,
        messages_fn=lambda d: d.faults,
    ),
    HeizomatDiagnosticTextDescription(
        key="active_warnings",
        translation_key="active_warnings",
        entity_category=EntityCategory.DIAGNOSTIC,
        messages_fn=lambda d: [*d.ack_warnings, *d.warnings],
    ),
    HeizomatDiagnosticTextDescription(
        key="active_fan_warnings",
        translation_key="active_fan_warnings",
        entity_category=EntityCategory.DIAGNOSTIC,
        messages_fn=lambda d: d.fan_warnings,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeizomatConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Heizomat TP20 sensors from a config entry."""
    coordinator = entry.runtime_data
    snapshot = coordinator.data
    entities: list[SensorEntity] = []

    for description in NUMERIC_SENSORS:
        primary_supported = description.register in snapshot.raw
        fallback_supported = (
            description.fallback_register is not None
            and description.fallback_register in snapshot.raw
        )
        if not primary_supported and not fallback_supported:
            continue
        enabled_default = (
            description.enabled_fn(snapshot) if description.enabled_fn is not None else True
        )
        entities.append(
            HeizomatNumericSensor(coordinator, entry, description, enabled_default=enabled_default)
        )

    for description in ENUM_SENSORS:
        if description.register not in snapshot.raw:
            continue
        enabled_default = (
            description.enabled_fn(snapshot) if description.enabled_fn is not None else True
        )
        entities.append(
            HeizomatEnumSensor(coordinator, entry, description, enabled_default=enabled_default)
        )

    for description in DIAGNOSTIC_TEXT_SENSORS:
        entities.append(HeizomatDiagnosticTextSensor(coordinator, entry, description))

    async_add_entities(entities)


class HeizomatNumericSensor(HeizomatEntity, SensorEntity):
    """Numeric holding-register sensor for Heizocontrol TP20."""

    entity_description: HeizomatNumericSensorDescription

    def __init__(
        self,
        coordinator: HeizomatDataUpdateCoordinator,
        entry: HeizomatConfigEntry,
        description: HeizomatNumericSensorDescription,
        *,
        enabled_default: bool = True,
    ) -> None:
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description
        self._attr_entity_registry_enabled_default = enabled_default

    @property
    def native_value(self) -> float | int | None:
        if self.coordinator.data is None:
            return None
        desc = self.entity_description
        raw_map = self.coordinator.data.raw
        if desc.register in raw_map:
            return decode_numeric(
                raw_map[desc.register],
                scale=desc.scale,
                signed=desc.signed,
                temp_sentinel=desc.temp_sentinel,
            )
        if desc.fallback_register is not None and desc.fallback_register in raw_map:
            return decode_numeric(
                raw_map[desc.fallback_register],
                scale=desc.fallback_scale,
                signed=desc.signed,
                temp_sentinel=desc.temp_sentinel,
            )
        return None


class HeizomatEnumSensor(HeizomatEntity, SensorEntity):
    """Enum holding-register sensor for Heizocontrol TP20."""

    entity_description: HeizomatEnumSensorDescription

    def __init__(
        self,
        coordinator: HeizomatDataUpdateCoordinator,
        entry: HeizomatConfigEntry,
        description: HeizomatEnumSensorDescription,
        *,
        enabled_default: bool = True,
    ) -> None:
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description
        self._attr_entity_registry_enabled_default = enabled_default

    @property
    def native_value(self) -> str | None:
        if self.coordinator.data is None:
            return None
        raw_code = self.coordinator.data.raw.get(self.entity_description.register)
        if raw_code is None:
            return None
        return self.entity_description.value_map.get(raw_code, UNKNOWN_ENUM_STATE)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.coordinator.data is None:
            return None
        raw_code = self.coordinator.data.raw.get(self.entity_description.register)
        if self.entity_description.attrs_fn is not None:
            return self.entity_description.attrs_fn(self.coordinator.data, raw_code)
        return {"raw_code": raw_code}


class HeizomatDiagnosticTextSensor(HeizomatEntity, SensorEntity):
    """Decoded bitfield message summary sensor."""

    entity_description: HeizomatDiagnosticTextDescription

    def __init__(
        self,
        coordinator: HeizomatDataUpdateCoordinator,
        entry: HeizomatConfigEntry,
        description: HeizomatDiagnosticTextDescription,
    ) -> None:
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> str | None:
        if self.coordinator.data is None:
            return None
        messages = self.entity_description.messages_fn(self.coordinator.data)
        return _format_messages_state(messages)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.coordinator.data is None:
            return None
        messages = self.entity_description.messages_fn(self.coordinator.data)
        return {"messages": messages, "count": len(messages)}
