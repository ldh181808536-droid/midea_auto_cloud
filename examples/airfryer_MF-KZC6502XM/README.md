# 美的空气炸锅 MF-KZC6502XM 定制示例

这套配置把美的美居 App 的空气炸锅菜单逻辑对齐到 Home Assistant：切换菜单只在 HA 本地更新图标、温度和时间，不会让机器发出操作声或提前启动；按下“开始”才一次性把当前菜单和本地温时下发设备。

## 包含文件

- `profile.json`：设备 Mapping 覆盖 profile（`profile: midea_air_fryer_t0x33_ctrl`，`mode: replace`），为 MF-KZC6502XM（`T0x33`）提供本地菜单、本地温时、暂停/继续/停止按钮和 10 个隐藏启动开关。
- `automation_menu_preset_sync.yaml`：切换本地菜单时同步 HA 本地预设温度/时长。
- `script_start_selected_menu.yaml`：按当前本地菜单调用对应隐藏启动开关，下发 `work_mode` + 当前温度 + 当前时长。
- `lovelace_card.yaml`：客厅视图厨房区的空气炸锅控制卡片。

## 部署步骤

前提：已安装并登录 `midea_auto_cloud`，家庭里能正常看到空气炸锅设备。

1. 导入设备 profile  
   进入 **设置 → 设备与服务 → Midea Auto Cloud → 配置 → 设备 Mapping 覆盖**，选择空气炸锅设备（名称通常是“美的空气炸锅 MF-KZC6502XM”），选择“粘贴 JSON”，粘贴 `profile.json` 全文并保存。保存后配置条目会自动重载一次。  
   也可以手工把 `profile.json` 复制为：
   ```text
   /config/.storage/midea_auto_cloud/mappings/midea_air_fryer_t0x33_ctrl.json
   ```
   并在 `overrides.json` 中把设备 ID 映射到 `midea_air_fryer_t0x33_ctrl`。

2. 创建自动化  
   把 `automation_menu_preset_sync.yaml` 添加到 `automations.yaml`（或通过界面 YAML 模式新建自动化），然后重载自动化。

3. 创建脚本  
   把 `script_start_selected_menu.yaml` 添加到 `scripts.yaml`，然后重载脚本。

4. 添加看板卡片  
   编辑仪表盘原始配置，把 `lovelace_card.yaml` 的卡片放进厨房视图即可。

## 菜单预设

| 菜单 | 温度 | 时长 |
| --- | --- | --- |
| 鸡翅 | 180℃ | 16 分钟 |
| 排骨 | 170℃ | 23 分钟 |
| 叉烧 | 170℃ | 30 分钟 |
| 虾类 | 180℃ | 10 分钟 |
| 鱼类 | 180℃ | 18 分钟 |
| 扒类 | 200℃ | 12 分钟 |
| 杂蔬 | 165℃ | 23 分钟 |
| 红薯 | 200℃ | 30 分钟 |
| 蛋挞 | 180℃ | 15 分钟 |
| 蛋糕 | 170℃ | 40 分钟 |

## 注意

- 示例中的实体 ID 前缀是 `chu_fang_mei_de_kong_qi_zha_guo_mf_kzc6502xm`；如果你的设备名称不同，请替换自动化、脚本和卡片中的实体 ID。
- 隐藏启动开关名称为 `启动-鸡翅` / `启动-排骨` / … / `启动-蛋糕`，只给开始脚本内部调用，不需要加到看板。
- 启动链路会真实下发 `work_switch: work` 命令，首次使用请放好食材再按开始。
