# v0.3 公开测试版

在 Windows 上使用 Python 3.10+ 和 .NET 9 Desktop Runtime。手机端适用于可安装 APK 的 HarmonyOS 4.2。

| 场景 | 当前验证 |
|---|---|
| Codex 开始、进行中、输出结束 | Windows 与 Mate 60 Pro+ 端到端通过 |
| 普通 ChatGPT 聊天 | Windows 已实测开始、进行中和输出结束 |
| Work 开始、进行中、输出结束 | Windows 已实测，手机待确认 |
| Work 等待操作、明确完成 | 支持按控件校准，待取得实机样本 |

公开源码不包含配对密钥、界面快照、旧版安装包或构建缓存。若要从源码构建 Windows 采集器，在项目根目录执行：

```powershell
dotnet publish windows/Observer -c Release --no-self-contained -o windows/observer-native
```

然后运行 `windows/start.cmd`。如果旧配对密钥已分享，先关闭服务，双击 `windows/reset-pairing.cmd`，再到手机填入新密钥。

欢迎报告普通聊天或 Work 的识别问题。请提供桌面 App 版本、界面语言、当前模式、实际与预期状态。请勿上传配对密钥、原始诊断文件或含私人聊天标题的截图。
