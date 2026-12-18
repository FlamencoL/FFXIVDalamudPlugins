# FFXIVDalamudPlugins
个人维护的《最终幻想 XIV》Dalamud 第三方插件源。

## 订阅地址

```
https://raw.githubusercontent.com/FlamencoL/FFXIVDalamudPlugins/main/pluginmaster.json
```

## 使用方法

1. 游戏内输入 `/xlsettings` 打开卫月设置
2. 进入"测试版"页签，在"自定义插件仓库"中粘贴上面的地址，勾选启用并保存
3. 输入 `/xlplugins` 打开插件安装器，搜索插件名安装

## 插件列表

| 插件 | 简介 |
| --- | --- |
| [Hotbar Font](https://github.com/FlamencoL/GlobalHotbarFontCN) | 将国服技能栏上带修饰键、字母或小键盘键的快捷键改为游戏内置的其他字体（默认 MiedingerMed，与国际服一致），并可转为大写 |
| [PluginRepoProxy](https://github.com/FlamencoL/PluginRepoProxy) | 在国外开着加速器玩国服时，让卫月访问插件仓库和下载插件的请求绕开加速器 |

## 其他插件源：MeowZWR 镜像

[MeowZWR/DalamudPlugin](https://github.com/MeowZWR/DalamudPlugin) 的 `pants.json`，去掉了 DownloadLink 中的 `https://meowrs.com/` 代理前缀，由 GitHub Actions 每天北京时间 08:00、12:00、18:00、23:00 自动同步：

```
https://raw.githubusercontent.com/FlamencoL/FFXIVDalamudPlugins/main/pants.json
```

其中的插件由 MeowZWR 汉化维护，本仓库只镜像插件列表，不修改插件本身。下载直连 GitHub Releases，国内网络可能需要自备代理。包含哪些插件以 [pants.json](pants.json) 为准。

## 免责声明
本仓库插件均为第三方工具，与 Square Enix 及 Dalamud 官方无关，使用风险自负。镜像插件的版权与问题反馈归原作者及 MeowZWR 所有，请前往对应仓库反馈。
