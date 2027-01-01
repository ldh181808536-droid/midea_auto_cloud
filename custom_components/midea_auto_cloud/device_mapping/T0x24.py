from homeassistant.const import Platform, UnitOfTemperature, UnitOfTime, PRECISION_HALVES
from homeassistant.components.sensor import SensorStateClass, SensorDeviceClass
from homeassistant.components.switch import SwitchDeviceClass

DEVICE_MAPPING = {
    "default": {
        "rationale": ["off", "on"],
        "queries": [{}],
        "centralized": ["temperature", "fire_level", "set_work_time_sec", "sub_type", "childLock_flag", "control_mode"],
        "entities": {
            Platform.NUMBER: {
                "temperature": {
                    "min": 25,
                    "max": 100,
                    "step": 1,
                },
                "fire_level": {
                    "min": 0,
                    "max": 100,
                    "step": 1,
                },
                "set_work_time_sec": {
                    "min": 60,
                    "max": 3600 * 3,
                    "step": 60,
                },
            },
            Platform.SELECT: {
                "work_switch": {
                    # 命令受理后 work_status/步骤/火力在设备侧要滞后几秒才跟上，
                    # 压制这段窗口的迟到读数，避免卡片闪回旧状态。
                    "related_fields": [
                        "work_status",
                        "cur_step",
                        "total_step",
                        "cur_fire_level",
                    ],
                    "options": {
                        "cancel": {"work_switch": "cancel"},
                        "schedule": {"work_switch": "schedule"},
                        "work": {"work_switch": "work"},
                        "pause": {"work_switch": "pause"},
                        "power_off": {"work_switch": "power_off"},
                        "power_on": {"work_switch": "power_on"}
                    }
                },
            },
            Platform.SENSOR: {
                "work_status": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "cur_temperature": {
                    "device_class": SensorDeviceClass.TEMPERATURE,
                    "unit_of_measurement": UnitOfTemperature.CELSIUS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "precision": PRECISION_HALVES
                },
                "cur_fire_level": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "cur_step": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                "total_step": {
                    "device_class": SensorDeviceClass.ENUM,
                },
                # 剩余时间：云端低频给一个秒数，显示层本地每秒递减，
                # 与美居 App 的倒计时表现一致。source 按优先级尝试不同
                # 物模型命名（0x24 不同批次固件命名有差异）。
                "work_time_remaining": {
                    "name": "剩余时间",
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.SECONDS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "icon": "mdi:timer-sand",
                    "countdown": {
                        "source": [
                            "work_time_remaining",
                            "workTimeRemaining",
                            "remaining_work_time",
                            "work_time",
                        ],
                        # work_switch 的取值由本映射固定（work/cancel/pause...），
                        # 用它做运行门控比猜 work_status 的枚举更可靠。
                        "running_when": {"work_switch": ["work"]},
                    },
                },
                "appointment_time_remaining": {
                    "name": "预约剩余时间",
                    "device_class": SensorDeviceClass.DURATION,
                    "unit_of_measurement": UnitOfTime.SECONDS,
                    "state_class": SensorStateClass.MEASUREMENT,
                    "icon": "mdi:timer-outline",
                    "countdown": {
                        "source": [
                            "appointment_time_remaining",
                            "appointmentTimeRemaining",
                            "appointment_time",
                        ],
                        "running_when": {
                            "work_switch": ["schedule"],
                        },
                    },
                },
            }
        }
    }
}
