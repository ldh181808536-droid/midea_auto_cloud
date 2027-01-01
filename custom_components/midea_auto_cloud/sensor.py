from datetime import timedelta

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import Platform, UnitOfTemperature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from .countdown import LocalCountdown
from .midea_entity import MideaEntity
from .platform_setup import async_setup_platform_entities


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor entities for Midea devices."""
    await async_setup_platform_entities(
        hass,
        config_entry,
        async_add_entities,
        Platform.SENSOR,
        lambda coordinator, device, manufacturer, rationale, entity_key, ecfg: MideaSensorEntity(
            coordinator, device, manufacturer, rationale, entity_key, ecfg
        ),
    )


class MideaSensorEntity(MideaEntity, SensorEntity):
    """Midea sensor entity."""

    def __init__(self, coordinator, device, manufacturer, rationale, entity_key, config):
        super().__init__(
            coordinator,
            device.device_id,
            device.device_name,
            f"T0x{device.device_type:02X}",
            device.sn,
            device.sn8,
            device.model,
            entity_key,
            device=device,
            manufacturer=manufacturer,
            rationale=rationale,
            config=config,
        )
        self._key_dynamic_unit = self._config.get("dynamic_unit")
        # Optional scaling for devices whose raw status value is not in the
        # unit reported by the cloud (e.g. water pressure sent in 0.1 bar steps).
        self._value_scale = self._config.get("value_scale")
        # 本地倒计时（空气炸锅/烤箱等剩余时间）：云端只给低频样本，
        # 显示层按本地时间递减，避免为倒计时把轮询打到秒级。
        self._countdown_cfg = self._config.get("countdown") or {}
        self._countdown_sources = self._countdown_cfg.get("source") or []
        if isinstance(self._countdown_sources, str):
            self._countdown_sources = [self._countdown_sources]
        self._countdown_running_when = self._countdown_cfg.get("running_when") or {}
        self._countdown = LocalCountdown() if self._countdown_cfg else None
        self._countdown_unsub = None
        if "suggested_display_precision" in self._config:
            self._attr_suggested_display_precision = self._config["suggested_display_precision"]
        if "options" in self._config:
            self._attr_options = self._config["options"]

    def _countdown_raw(self):
        """Return the first present remaining-seconds attribute."""
        for attribute in self._countdown_sources:
            value = self._get_nested_value(attribute)
            if value is not None:
                return value
        return None

    def _countdown_running(self, raw) -> bool:
        """Whether the device is currently counting down.

        门控字段可能存在也可能不存在（不同固件上报的物模型不同）：
        只有门控字段确实存在且明确不匹配时才判定为停止，
        字段缺失时退回"剩余时间 > 0 即视为运行中"，避免倒计时完全不跑。
        """
        conditions = self._countdown_running_when
        if conditions:
            evaluated = True
            matched = True
            for attribute, allowed in conditions.items():
                current = self._get_nested_value(attribute)
                if current is None:
                    evaluated = False
                    continue
                if not isinstance(allowed, (list, tuple, set)):
                    allowed = [allowed]
                if str(current) not in {str(item) for item in allowed}:
                    matched = False
            if evaluated:
                return matched
        try:
            return raw is not None and float(raw) > 0
        except (TypeError, ValueError):
            return False

    async def async_added_to_hass(self) -> None:
        """Start the one-second display tick for local countdowns."""
        await super().async_added_to_hass()
        if self._countdown is None:
            return

        @callback
        def _tick(_now) -> None:
            # 只在真正倒计时期间每秒刷新，空闲时完全不写状态。
            if self._countdown.active:
                self.async_write_ha_state()

        self._countdown_unsub = async_track_time_interval(
            self.hass, _tick, timedelta(seconds=1)
        )

    async def async_will_remove_from_hass(self) -> None:
        """Stop the display tick."""
        if self._countdown_unsub is not None:
            self._countdown_unsub()
            self._countdown_unsub = None
        await super().async_will_remove_from_hass()

    @property
    def extra_state_attributes(self):
        """Expose the cloud sample behind a local countdown (for debugging)."""
        if self._countdown is None:
            return None
        used = None
        for attribute in self._countdown_sources:
            if self._get_nested_value(attribute) is not None:
                used = attribute
                break
        attrs = self.device_attributes or {}
        # 不同批次固件对剩余时间的命名不一致：把设备实际回报的
        # work/time/appoint 相关字段一并列出，方便确认真实字段名。
        related = {
            key: value
            for key, value in attrs.items()
            if any(
                hint in key.lower()
                for hint in ("work", "time", "appoint", "remain", "left", "step")
            )
        }
        return {
            "countdown_source": used,
            "countdown_raw": self._countdown_raw(),
            "countdown_running": self._countdown._running,
            "countdown_local": True,
            "related_fields": related,
        }

    @property
    def native_unit_of_measurement(self):
        """Return the native unit (static or device attribute driven).

        If mapping provides dynamic_unit key (e.g. "temperature_unit"), it is read from device attributes:
        - 1 => Fahrenheit
        - 0/others => Celsius
        """
        if isinstance(self._key_dynamic_unit, str):
            raw = self._get_nested_value(self._key_dynamic_unit)
            try:
                value = int(raw)
            except (TypeError, ValueError):
                value = 0
            return UnitOfTemperature.FAHRENHEIT if value == 1 else UnitOfTemperature.CELSIUS
        return super().native_unit_of_measurement

    @property
    def native_value(self):
        """Return the native value of the sensor."""
        # 倒计时传感器：以云端样本锚定，按本地时间递减
        if self._countdown is not None:
            raw = self._countdown_raw()
            running = self._countdown_running(raw)
            self._countdown.observe(raw, running)
            remaining = self._countdown.remaining()
            return None if remaining is None else int(round(remaining))

        # Use attribute from config if available, otherwise fall back to entity_key
        attribute = self._config.get("attribute", self._entity_key)
        value = self._get_nested_value(attribute)
        
        # Handle invalid string values
        if isinstance(value, str) and value.lower() in ['invalid', 'none', 'null', '']:
            return None
            
        # Try to convert to number if it's a string that looks like a number
        if isinstance(value, str):
            try:
                # Try integer first
                if '.' not in value:
                    value = int(value)
                else:
                    value = float(value)
            except (ValueError, TypeError):
                # If conversion fails, return None for numeric sensors
                # or return the original string for enum sensors
                device_class = self._config.get("device_class")
                if device_class and "enum" not in device_class.lower():
                    return None
                return value
                
        if self._value_scale is not None and isinstance(value, (int, float)):
            try:
                return value * float(self._value_scale)
            except (TypeError, ValueError):
                return value

        return value
