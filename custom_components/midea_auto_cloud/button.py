from homeassistant.components.button import ButtonEntity
from homeassistant.const import Platform
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .core.logger import MideaLogger
from .data_coordinator import MideaDataUpdateCoordinator
from .midea_entity import MideaEntity
from .platform_setup import async_setup_platform_entities


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up button entities for Midea devices."""
    await async_setup_platform_entities(
        hass,
        config_entry,
        async_add_entities,
        Platform.BUTTON,
        lambda coordinator, device, manufacturer, rationale, entity_key, ecfg: MideaButtonEntity(
            coordinator, device, manufacturer, rationale, entity_key, ecfg
        ),
    )
    account_bucket = (
        hass.data.get(DOMAIN, {}).get("accounts", {}).get(config_entry.entry_id)
    )
    if account_bucket:
        async_add_entities(
            MideaRefreshButton(coordinator)
            for coordinator in account_bucket.get("coordinator_map", {}).values()
            if coordinator is not None
        )


class MideaRefreshButton(CoordinatorEntity[MideaDataUpdateCoordinator], ButtonEntity):
    """Trigger an immediate cloud poll for this Midea device."""

    _attr_has_entity_name = True
    _attr_name = "立即刷新"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator: MideaDataUpdateCoordinator) -> None:
        super().__init__(coordinator)
        device = coordinator.device
        self._attr_unique_id = f"{DOMAIN}.{device.device_id}_manual_refresh".lower()
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(device.device_id))},
            model=getattr(device, "model", None),
            serial_number=getattr(device, "sn", None),
            manufacturer="Midea",
            name=device.device_name,
        )

    async def async_press(self) -> None:
        await self.coordinator.async_manual_refresh()


class MideaButtonEntity(MideaEntity, ButtonEntity):
    """Midea button entity."""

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

    async def async_press(self) -> None:
        """Handle the button press."""
        # 从配置中获取要执行的命令或操作
        command = self._config.get("command")
        attribute = self._config.get("attribute", self._entity_key)
        value = self._config.get("value")
        
        # 判断是否为中央空调设备（T0x21）
        is_central_ac = self._device.device_type == 0x21 if self._device else False
        
        if command:
            # 如果配置中指定了命令，执行该命令
            if isinstance(command, dict):
                # 如果是字典，可能需要发送多个属性
                await self.async_set_attributes(command)
            elif isinstance(command, str):
                # 如果是字符串，可能是特殊命令类型
                await self._async_execute_command(command)
        elif value is not None:
            # 如果配置中指定了值，设置该属性值
            await self.async_set_attribute(attribute, value)
        else:
            # 默认行为：如果没有指定命令或值，记录警告
            MideaLogger.warning(
                f"Button {self._entity_key} has no command or value configured"
            )

    async def _async_execute_command(self, command: str) -> None:
        """Execute a special command."""
        # 这里可以处理特殊的命令类型
        # 例如：重启、重置、测试等
        if command == "reset" or command == "restart":
            # 可以在这里实现重置或重启逻辑
            MideaLogger.debug(f"Executing {command} command for button {self._entity_key}")
        else:
            # 对于其他命令，可以通过 coordinator 发送
            await self.coordinator.async_send_command(0, command)

