<p align="center"><img src="src/silverpalace/icon_public.png" width="160" alt="SilverPalace 自动助手图标"></p>

<h1 align="center">SilverPalace 白银之城自动助手</h1>

一个窗口管两个活动脚本：

| 活动 | 脚本 | 做什么 |
|---|---|---|
| 竞秘 · 红藤秘弈 | `silverpalace.campaign` → `silverpalace.pilot` | 自动打完每个角色的三个难度，3/3 后切到下一个角色；输了直接重新挑战；从不点「红藤尽头」；界面默认勾选自动领奖，每次消耗 5 行程，遇到补充提示只取消 |
| 咖啡工坊 | `silverpalace.coffee` | 日常营业：自动打所有未通关关卡并领奖；日常·速刷：理论与实践做 5 杯就退出领奖，循环到体力不够；峰值营业：每局做满并领奖，循环到体力不够 |

## 下载即用（不用装 Python）

到 [Releases](https://github.com/Gloaming02/silverpalace-auto/releases) 下载，二选一：

- `SilverPalace-*-win64.zip`：解压到一个固定文件夹，双击 `SilverPalace\SilverPalace.exe`。不要在压缩包里直接双击。进度和日志存在这个文件夹里。
- `SilverPalace-*.exe`：单文件，双击即用。第一次会解压到 `%LOCALAPPDATA%\SilverPalace`（几秒），以后直接打开。

再双击一次只会把已开的窗口调到前面，不会开第二个。界面窗口会按屏幕大小和游戏位置自动摆放，拖过的大小位置会记住。

## 使用前须知

1. **游戏客户区必须是 1920×1080**（窗口化或全屏都行）。竞秘的识别按这个分辨率做，其他分辨率会直接停下并提示「游戏最小化或尺寸变化」。
2. **游戏语言：竞秘支持简体中文和繁體中文**。游戏是繁體时，在助手的竞秘页勾选「游戏是繁體中文」（繁體支持是新加的，按字逐个转成简体再识别，尚未在完整对局里验证；如果台版用词和简体版不同，会停下并在运行记录里写出读到的文字）。咖啡工坊目前只支持简体中文界面，它的模板图片是从简体界面截的。助手自己的界面和运行记录也可以显示成繁體：点窗口右上角的「繁體介面」，再点「简体界面」换回来（只改显示，日志文件仍是简体；这个开关和游戏语言互不影响）。
3. **竞秘需要 Windows 自带的、与游戏语言相同的文字识别（OCR）**：程序不附带识别模型，用系统 OCR。系统语言和游戏语言一致时一般已自带（简体 Windows 配简体游戏，繁體 Windows 配繁體游戏）；不一致时要先装一次，用管理员 PowerShell 运行 `Add-WindowsCapability -Online -Name "Language.OCR~~~zh-CN~0.0.1.0"`（繁體是 `zh-TW`）。没装时竞秘会停下并提示「缺少文字识别语言包」。咖啡工坊不需要。
4. **需要管理员权限**：游戏以管理员运行，点击助手也必须是管理员。打开程序时会弹出一次「是否允许此应用更改设备」，点「是」；点「否」程序不会打开。
5. **运行时会占用鼠标**：游戏不接受后台点击，每次点击会把游戏短暂切到前台，挂机时没法正常用电脑。游戏窗口不能最小化（被别的窗口挡住没关系）。
6. **首次打开可能弹出「Windows 已保护你的电脑」**：程序没有数字签名，点「更多信息 → 仍要运行」。
7. 游戏放在第二块屏幕上运行未经测试。

## 从源码启动

需要 [uv](https://docs.astral.sh/uv/)（它会按 `uv.lock` 装好 Python 3.11 和全部依赖，不需要 pip）：

```
uv sync
uv run silverpalace
```

- 程序打开时就要管理员权限（弹一次 UAC），之后竞秘的点击助手和咖啡脚本都不再弹窗。
- 从源码运行时，日志和进度存在 `%LOCALAPPDATA%\SilverPalace\data`。
- 开始之后如果没有跑起来，运行记录里会写原因。第一次玩竞秘请先手动打完新手教学。
- 两个脚本不能同时跑。F8 随时停止。

## 开发

```
uv run pytest                 # 测试
uv run ruff check .           # 检查
uv run ruff format .          # 格式化
uv build                      # 打 wheel / sdist 到 dist
powershell -ExecutionPolicy Bypass -File build.ps1 -Public   # 在 dist_public 生成 ZIP 和单文件 EXE
```

运行时依赖只有 `numpy`、`opencv-python-headless`、`pillow`（见 `pyproject.toml`）。不含任何识别模型或机器学习运行库：文字用 Windows 自带 OCR，手牌和咖啡界面用模板图片匹配。

推送 `v<版本号>` 标签后，GitHub Actions 会测试、打包并发布（`.github/workflows/release.yml`）；版本号只写在 `pyproject.toml`。

## 主要文件（`src/silverpalace/`）

- `app.py` 界面，`__main__.py` 入口（`python -m silverpalace [card|clicker|coffee|selftest]`）
- `campaign.py` 菜单流程（开局、结算、领奖、换角色）
- `pilot.py` 局内循环（出牌、弃牌、商店）
- `strategy.py` / `advise.py` / `market.py` / `score.py` 决策和计分
- `look.py` 文字识别（Windows OCR，经 `ocr_server.ps1`）、`capture.py` 后台截图、`recog.py` 手牌识别（`templates/`）
- `clicker.py` 管理员点击助手（127.0.0.1:47321）
- `coffee.py` 咖啡工坊（界面模板在 `coffee_ui/`）
- `HANDOFF.md` 机制、攻略和交接说明

## 声明

非官方的个人自动化工具，与游戏开发商无关。使用前请确认符合游戏规则，风险自负。MIT 许可。


### 发布包检查

`build.ps1` 用 `uv.lock` 锁定的环境打包，移除 OpenCV 可选的视频解码库，并运行打包后程序的自检（各部分能导入、模板和 OCR 脚本齐全）。`-Public` 还会检查发行包：不得含模型文件（`.onnx`、`.pt`、`.npz`）、机器学习运行库或开发工具，并校验 ZIP、EXE 的压缩数据。任一检查失败都会停止构建。
