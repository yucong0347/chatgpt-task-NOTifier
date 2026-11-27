# ChatGPT 任务悬浮窗提醒器 v0.3

这是可运行的 Windows 采集服务和可构建的 Android 悬浮窗项目。针对 Windows 独立 ChatGPT App；不依赖浏览器扩展，不注入 App，不读取登录凭证或内部接口。无第三方 Python 依赖。

**交付状态：Windows 状态逻辑和 HTTP 服务测试通过；Android APK 已构建并通过签名验证；没有完成 ChatGPT 桌面 App / Mate 60 Pro+ 实机联调。Work 需要按当前版本的实际控件校准，不能声称开箱即用地识别所有 Work 任务。**

## 1. Windows 启动

需要 Windows 10/11、Windows PowerShell 5.1、Python 3.10 或更高版本（勾选安装器的 PATH 选项）。解压后双击 `windows/start.cmd`。

启动器会监听所有本地网卡的 TCP 8765，并显示配对密钥。在 Windows 防火墙提示中仅允许可信的专用网络；若无提示且手机连接失败，可在防火墙高级设置中为 Python 创建 TCP 8765 入站规则，范围限专用网络/本地子网。不要把端口映射到公网。

命令行等价操作：

```powershell
cd windows
python notifier.py --bind 0.0.0.0
```

用 `ipconfig` 找到连接手机同一 Wi-Fi 的电脑 IPv4，例如 `192.168.1.10`。手机应填写 `http://192.168.1.10:8765`，不能填 `127.0.0.1`。

默认直接执行 `python notifier.py` 仅监听电脑本机。关闭控制台或 Ctrl+C 停止服务。删除 `windows/.pairing-token` 后重启可重置密钥；不要把此文件分享给别人。

先打开并还原 ChatGPT 桌面主窗口，保持目标聊天/Work 任务可见。无需自动点击、发送消息或管理员权限。此程序不会替你发送或批准操作。

## 2. 构建并安装手机悬浮窗

适用目标是允许安装 Android APK 的 HarmonyOS 4.2。不是 HarmonyOS NEXT 原生应用，不能保证所有华为固件均允许同样的后台行为。项目不依赖 Google Play 服务。

已提供预编译的 ChatGPT-Notifier-v0.3.apk。直接传到手机安装后，跳到本节的手机设置步骤。若需自行从源码重新构建，推荐在 Android Studio 中打开 `android` 文件夹，使用 JDK 17，安装 Android SDK Platform 35 和 Build Tools，配置 Gradle 8.9。项目固定使用 Android Gradle Plugin 8.7.3。此源码包没有附带 Gradle wrapper 二进制；首次导入如提示 Gradle 路径，请使用本机 Gradle 8.9，或先执行下列命令生成 wrapper。

在已安装 Gradle 8.9、JDK 17 且 SDK 配置完成的环境：

```powershell
cd android
gradle wrapper --gradle-version 8.9
.\gradlew.bat assembleDebug
```

首次构建需要网络下载 Android 插件/工具。如命令行找不到 SDK，在 `android/local.properties` 写入本机 `sdk.dir=C:/Users/你的用户名/AppData/Local/Android/Sdk`，或设置 ANDROID_HOME。

输出：`android/app/build/outputs/apk/debug/app-debug.apk`。通过 USB/华为分享等传入手机，确认来源后安装。debug APK 适合个人测试使用。

手机打开“ChatGPT 状态悬浮窗”：

1. 输入电脑根地址及电脑控制台显示的完整配对密钥。
2. 点击“允许显示在其他应用上层”，开启此应用的悬浮窗权限，再返回。
3. 点击“保存并启动悬浮窗”，允许通知。
4. 悬浮窗初始位于屏幕左上角、系统状态栏下方。可拖动，双击打开设置；设置页或常驻通知均可停止。
5. 若熄屏/后台后停止刷新，在手机“应用启动管理”中查找此应用，按需允许后台运行。具体入口随固件变化。

**它是普通应用悬浮窗，不是写入手机系统状态栏的图标，也不是华为系统实况窗。** 锁屏、权限页或其他受保护界面可能隐藏它。应用被系统终止后需要重新打开启动；不使用不受控的自动重启。

## 3. 检测依据

| 手机显示 | 检测依据 | 边界 |
|---|---|---|
| 检测到开始 | 首次观察到可见、启用的“停止生成/Stop generating”等按钮 | 短于采样间隔的任务可能漏过 |
| 进行中 | 后续仍观察到生成控件，或匹配已校准任务控件 | 不代表模型正在思考，也不代表进度 |
| 等待操作 | 匹配自己校准的特定 Work 控件 ID + 名称 | 默认没有猜测性的等待操作规则 |
| 明确完成 | 匹配自己校准的特定任务完成控件 ID + 名称 | 默认不通过静止、计时或窗口消失推断完成 |
| 输出已结束（完成/中断未区分） | 观察到生成后，停止控件消失，发送控件连续两次可用 | 手动停止也会进入此状态；不等于任务成功 |
| 就绪（未观测到任务） | 发送控件可用且没有观察到当前任务开始 | 不等于所有 Work 后台任务已完成 |
| 状态未知 | 超时、窗口最小化/消失、多个窗口、范围不明、控件冲突、未识别控件、断线 | 不以猜测填补缺失信息 |

每次采样后等待约 2 秒，UIA 子进程最多运行 8 秒。正常结束需两次稳定观测。服务采样超过 12 秒未更新则返回未知；手机请求失败立即未知，超过 10 秒无成功响应也会显示未知。没有任何真实思考百分比；协议 `progress` 永远为 `null`。

窗口句柄、UIA 文档 RuntimeId 及窗口标题的本地哈希共同用于重置观测状态。它们不是 ChatGPT 官方任务 ID。切换到同名聊天且文档 RuntimeId 不变时仍可能无法辨认，故结束仅称“输出已结束”，不称成功完成。

## 4. Work 校准及诊断

先运行：

```powershell
cd windows
python notifier.py --diagnose
```

该命令输出当前 ChatGPT 窗口的可见按钮 name/id/enabled、文档范围及标题哈希，不读取输入框值或对话正文 TextPattern。**按钮名称仍可能包含用户自定义内容；发送诊断结果前自行检查。** 普通状态接口不会发送这些名称，只发送有限状态及原因。

如果存在多个 ChatGPT 主窗口，默认返回未知。通过 PowerShell `Get-Process ChatGPT | Select-Object Id,MainWindowHandle` 找到目标句柄，用 `--window 十进制句柄` 指定，包括诊断时也可以指定。

在 Work 实际“运行/等待批准/完成”时各诊断一次。只有能确认是**当前任务专用状态按钮**，且该按钮有稳定的非空 AutomationId，才把它加入规则。不要把侧栏的历史完成任务、通用“允许”按钮或普通聊天生成的控件作为任务完成依据。

复制 `windows/rules.example.json` 为 `windows/rules.json`，填写实际值，格式例如：

```json
{"rules":[{"id":"请替换为实际ID","name":"请替换为实际按钮名称","state":"waiting"}]}
```

用 `python notifier.py --bind 0.0.0.0 --rules rules.json` 启动。支持的 state 为 running、waiting、completed，名称及 ID 必须同时精确匹配。没有内置虚构的 Work ID。

如果 Work 只暴露普通文本、画布、无稳定 ID 的按钮，或任务在未打开的聊天中运行，本版不能可靠识别其等待/完成状态。保持未知是预期行为。此时下一步需要真实版本的脱敏 UIA 诊断样本来编写并验证适配器；本版不做 OCR 猜测，也不私自访问内部接口。

## 5. 测试

在项目根目录：

```powershell
python -m unittest discover -s tests -v
```

15 项测试覆盖：开始/进行中/结束、停止后恢复、空闲不误报完成、文档/标题切换、窗口消失、无文档、禁用/冲突/多个控件、未校准 Work、已校准等待/完成、HTTP 配对鉴权、状态结构、采样过期。测试结果见 `TEST-RESULTS.txt`。

演示端到端通信（显著标为演示，非真实状态）：

```powershell
cd windows
python notifier.py --bind 0.0.0.0 --demo
```

手机配对后应循环看到就绪/开始/进行中/等待/明确完成/未知。随后关闭 demo，改用真实启动命令。

实机验收请按顺序操作：

1. 开始一个长回复，看到“开始→进行中”。自然结束和手动停止都只能报告“输出已结束”。
2. 最小化/关闭 ChatGPT，应显示未知，而不是完成。
3. 运行中切换聊天，确认不会报告原任务明确完成。
4. 校准 Work 前，未识别控件应未知；校准后分别触发运行/等待/完成，并检查侧栏历史任务不会触发规则。
5. 关闭 Windows 服务或断开 Wi-Fi，手机应显示未知。恢复后应重新获取状态。
6. 手机切到其他应用，确认左上角悬浮窗保持；锁屏十分钟后再检查后台是否被固件回收。
7. 更换错误密钥，手机应显示 HTTP 401；不能继续显示上一次进行中的状态。

## 6. 限制与数据

- 当前环境没有旧版文件，也无法读取引用聊天附件，因此没有宣称迁移旧版功能。
- 当前环境没有正在运行的 ChatGPT App，真实检测器仅验证了缺失窗口返回未知的路径；未验证当前版本的按钮名称。UIA 是微软支持的系统接口，但 ChatGPT 的控件结构随版本可变，并非 OpenAI 提供的任务状态 API。
- 不监视浏览器、不监视隐藏/未打开的所有聊天，不提供全账户任务列表。只能观察当前选定窗口的暴露控件；普通聊天与 Work 模式不通过猜测分类。
- 全过程无思考内容读取、无真实思考进度或耗时倒推百分比。
- HTTP + Bearer 密钥适合可信局域网。明文流量在网络上不加密；不适合公共 Wi-Fi 或互联网。如需远程使用，应另行配置加密隧道或 HTTPS 网关。
- 密钥保存在电脑 `.pairing-token` 与手机应用私有设置中；手机禁止云备份。服务没有跨域授权、没有远程控制接口、不记录访问日志。电脑诊断结果默认不保存。
- 本版没有后台自启、开机启动、跨网发现、手机常驻保活承诺。省电策略、通知权限和悬浮窗权限均由手机系统决定。

## 官方依据

- Windows UI Automation：https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-uiautomationoverview
- Android 悬浮窗权限：https://developer.android.com/reference/android/Manifest.permission#SYSTEM_ALERT_WINDOW
- Android 前台服务类型：https://developer.android.com/reference/android/content/pm/ServiceInfo
