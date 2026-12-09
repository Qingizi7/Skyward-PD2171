# Skyward Recovery for iQOO 9 /9 Pro（PD2171 / V2171A）

vivo iQOO 9 的第三方 Recovery，基于 [Kirk Lin](https://github.com/kirklin) 的
[Skyward](https://github.com/kirklin/skyward)，参考
[Qingizi7/Skyward-PD2301](https://github.com/Qingizi7/Skyward-PD2301) 移植适配。

Skyward 不是一个自制的 TWRP 内核，而是一个用 Rust 重写的独立 recovery：自己画界面、自己做输入与解密，
设备信息、密钥服务等全部从手机已安装系统的分区里读取，而不是硬编码在配置里。

> 本仓库只包含**源码、设备配置与构建脚本**，不包含原厂分区镜像。刷入第三方 recovery 前请先做好备份。

---

## 设备

| 项目 | 值 |
| --- | --- |
| 机型 | iQOO 9（PD2171） |
| 平台 | SM8450，全新一代骁龙 8（Snapdragon 8 Gen 1） |
| 屏幕 | 1080 × 2376，density 480 |
| 系统 | OriginOS 5 / Android 15（firmware 15.3.19.0.W10） |
| 分区 | **非 A/B**，独立 recovery 分区 + 动态分区（super） |
| 原厂 recovery | `100,663,296` 字节，SHA-256 `6fd0efa75b4bdbe7a825331454104fd550860067c85c290e09b53f636fd18472` |

## 功能状态

本项目已在本地完成编译与打包，**尚未在真机上逐项验证**。

| 功能 | 状态 | 备注 |
| --- | --- | --- |
| 显示 / 触摸 / 亮度 | 已适配 | 1080×2376@480，`vivo_ts` |
| data 解密（FBE） | 已适配 | KeyMint + Gatekeeper，依赖原厂 HAL |
| 安装 ZIP / 镜像 | 已适配 | 支持带安装脚本的 zip、boot/recovery/dtbo/vbmeta 等镜像 |
| 备份 / 恢复 | 已适配 | EFS：`modemst1`、`modemst2`、`fsg`、`fsc`、`persist` |
| WLAN | 已适配 | QCA6490，驱动模块从 vendor 分区加载 |
| OTG U 盘 | 已适配 | `dwc3_vusb` 的 `host_mode` |
| 震动反馈 | 已适配 | AW8697，`/sys/class/leds/vibrator/{duration,activate}` |
| ADB / MTP | 已适配 | 已注入系统分区 APEX 中的完整 `adbd`（原厂 ramdisk 只有 minadbd） |
| 截图 | 已适配 | 音量 + 电源 |
| fastbootd | 保留原厂 | 原厂 ramdisk 自带 |
| A/B 槽位切换 / 双系统 / A/B OTA | **不支持** | 本机没有 A/B 槽位 |

## 非 A/B 适配（与上游 / PD2301 的差异）

| 改动 | 文件 | 原因 |
| --- | --- | --- |
| 新增 `set_ab()` / `ab()` / `working_slot()`；无 A/B 时 `Slot::suffix()` 返回空串 | `skyward-vab/src/lib.rs` | 本机所有分区都**没有** `_a`/`_b` 后缀 |
| `booted_slot()` 改用 `working_slot()`；恢复入口与 UI 入口按配置设置 A/B 标志 | `skyward/src/main.rs` | 无 A/B 时不能报 "not an A/B device" |
| 挂载、刷写、备份、relabel 等工作改用工作槽位 | `skyward/src/ui.rs`、`skyward/src/backup.rs` | 同上 |
| 安装镜像时无 A/B 则隐藏槽位选择 | `skyward-ui/src/pages.rs` | 没有别的槽位可写 |
| boot control 服务变为可选 | `skyward-programs/src/secure.rs` | 部分非 A/B 机型没有 boot HAL |
| 模块逐个加载、失败不中断 | `skyward/src/main.rs` | 避免一个机型专用模块缺失导致整个恢复环境起不来 |
| 脚本安装不再要求 A/B 槽位；vivo 全量包自行重建动态分区时不再预映射 | `skyward-install/src/run.rs` | 本机非 A/B；预映射会让 updater 的 `update_dynamic_partitions` 失败 |
| 安装前挂载 /cache、建立 `/dev/block/mapper` | `skyward-install/src/run.rs` | updater 的补丁空间检查与 libdm 需要 |
| `ro.vivo.os.version` 采用已安装系统的值 | `skyward/src/main.rs` | 恢复 ramdisk 可能比已安装系统新，避免 updater 版本误判 |
| 全量包安装前停止手机分区上的服务并移除动态分区映射 | `skyward/src/services.rs`、`skyward/src/ui.rs`、`skyward-install/src/run.rs` | vendor 服务占用分区会让 updater 的 `unmap vendor` 报 Device or resource busy；init 自己拉起的服务还要先 `ctl.stop` |
| 设备信息读取改用工作槽位 | `skyward-info/src/lib.rs` | 非 A/B 也能读到已安装系统的 build.prop |
| 配置校验允许更新包文件名不含版本号 | `skyward-config/src/lib.rs` | vivo 全量包以时间戳 + 哈希命名 |
| `skyward-pack` 新增 `--adbd`、`--drop`，`--mono-license` 改为可选 | `skyward-pack/src/main.rs` | 注入完整 adbd、腾出 ramdisk 空间、复用原厂字体 |
| 设备配置 | `devices/pd2171.toml` | 屏幕、触摸、WLAN、震动、备份分区、原厂包地址与校验和 |
| `libs/libcurl.so` | 从本机 system 分区提取 | `ssgtzd` 依赖 libcurl，而原厂 recovery ramdisk 没有 |
| 字体复用原厂 `HYQiHei-EZS.ttf` / `DroidSansMono.ttf` | `build.sh` | 96 MiB 分区里还要放 52 MB 内核，MiSansVF 太大 |

## 构建

依赖：

- Rust `1.92.0`（`upstream/rust-toolchain.toml` 已固定）与 `aarch64-linux-android` target
- Android NDK r29（`ANDROID_NDK_HOME`）
- `lz4` 命令行（打包 ramdisk 时调用）
- Python 3（仅用于下载原厂包）

```bash
rustup toolchain install 1.92.0
rustup target add --toolchain 1.92.0 aarch64-linux-android

# 1. 只下载原厂 recovery.img（约 62 MB 压缩，校验 SHA-256）
python3 tools/fetch_stock.py

# 2. 准备完整 adbd：从已开机的同版本手机直接取出
adb pull /system/bin/adbd stock/adbd

# 3. 编译并打包
ANDROID_NDK_HOME=/path/to/android-ndk-r29 ./build.sh
```

产物：`out/skyward-pd2171.img`（填满 96 MiB recovery 分区，末尾为 Skyward 自己生成的未签名 AVB footer）。

本次构建结果：

```
size    100,663,296 bytes
sha256  e3cbcefd934d8318a27a962424f8b68e07fccfbb4ffed216902bb353d402568e
kernel  51,923,036 bytes（与原厂一致）
ramdisk 44,424,241 bytes（lz4 压缩后）
```

原厂 ramdisk 48.5 MB，为了给 Skyward、adbd 和字体腾空间，打包时移除了：

- `vendor/lib/modules/qca_cld3_qca6490.ko`（WLAN 驱动改为从 vendor 分区加载）
- `system/bin/aria2c`
- `system/bin/wget`

## 刷入

前提：Bootloader 已解锁（vivo 的深度测试 / 解锁流程），并且 **不要重新上锁**。

```bash
# 备份原厂 recovery（stock/recovery.img 已由 fetch_stock.py 下载）
fastboot flash recovery stock/recovery.img

# 刷入 Skyward
fastboot flash recovery out/skyward-pd2171.img
```

非 A/B 机型进入 recovery 的方法与原厂相同（关机后按住电源 + 音量上，具体以 vivo 的按键约定为准）。
首次进入建议先在「备份」中备份 EFS 与 boot/recovery，再尝试解密和刷机。

## 已知限制

- **未在真机验证**：显示、触摸、解密、WLAN、OTG、震动等模块均已按 PD2171 的原厂驱动与路径配置，
  但本仓库的构建环境无法接真机，功能状态以实机测试为准。
- 不支持 A/B 槽位切换、双系统与 A/B OTA；vivo 的全量包是 block OTA（`*.new.dat`），
  Skyward 会把包交给 vivo 自己的 `update-binary` 执行，动态分区由它重建。
  vivo 包内的版本/机型校验与防回滚仍然生效，Skyward 不绕过这些检查。
- 镜像使用未签名 AVB footer：Bootloader 必须处于解锁状态；重新上锁会导致无法启动。
- `stock/adbd` 必须与 15.3.19.0 同版本（从本机 `adb pull /system/bin/adbd` 最稳妥），否则可能因依赖库版本不匹配而无法启动。
- 解密依赖原厂 KeyMint / Gatekeeper / `qseecomd` / `ssgtzd`；`ssgtzd` 需要的 `libcurl.so` 已从本机 system 分区提取并放入 `libs/`。
- 震动强度与时长参数（`click = 40`、`ticks = 15`）沿用 PD2301 的经验值，实机若手感不对可在
  `devices/pd2171.toml` 中调整。

## 目录

```
devices/pd2171.toml     设备配置（屏幕、模块、WLAN、震动、备份、原厂包）
libs/libcurl.so         本机 system 分区的 libcurl，供 ssgtzd 使用
tools/fetch_stock.py    从 vivo 全量包按 HTTP Range 取出并校验 recovery.img
build.sh                编译 + 打包
out/                    构建产物
stock/                  原厂 recovery.img 与 adbd（.gitignore 已忽略）
upstream/               Skyward 源码（含非 A/B 适配补丁）
```
