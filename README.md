<p align="center"><img src="src/silverpalace/icon_public.png" width="160" alt="SilverPalace 自動助手圖示"></p>

<h1 align="center">SilverPalace 白銀之城自動助手</h1>

一個視窗管兩個活動腳本：

| 活動 | 腳本 | 做什麼 |
|---|---|---|
| 競秘 · 紅藤秘弈 | `silverpalace.campaign` → `silverpalace.pilot` | 自動打完每個角色的三個難度，3/3 後切到下一個角色；輸了直接重新挑戰；從不點「紅藤盡頭」；介面預設勾選自動領獎，每次消耗 5 行程，遇到補充提示只取消 |
| 咖啡工坊 | `silverpalace.coffee` | 日常營業：自動打所有未通關關卡並領獎；日常·速刷：理論與實踐做 5 杯就退出領獎，循環到體力不夠；峰值營業：每局做滿並領獎，循環到體力不夠 |

## 下載即用（不用裝 Python）

到 [Releases](https://github.com/Gloaming02/silverpalace-auto/releases) 下載，二選一：

- `SilverPalace-*-win64.zip`：解壓縮到一個固定資料夾，雙擊 `SilverPalace\SilverPalace.exe`。不要在壓縮包裡直接雙擊。進度和日誌存在這個資料夾裡。
- `SilverPalace-*.exe`：單檔案，雙擊即用。第一次會解壓縮到 `%LOCALAPPDATA%\SilverPalace`（幾秒），以後直接開啟。

再雙擊一次只會把已開的視窗調到前面，不會開第二個。介面視窗會按螢幕大小和遊戲位置自動擺放，拖過的大小位置會記住。

## 使用前須知

1. **遊戲客戶區必須是 1920×1080**（視窗化或全屏都行）。競秘的識別按這個解析度做，其他解析度會直接停下並提示「遊戲最小化或尺寸變化」。
2. **遊戲語言：競秘支援簡體中文和繁體中文**。遊戲是繁體時，在助手的競秘頁勾選「遊戲是繁體中文」（繁體支援是新加的，按字逐個轉成簡體再識別，尚未在完整對局裡驗證；如果台版用詞和簡體版不同，會停下並在執行記錄裡寫出讀到的文字）。咖啡工坊目前只支援簡體中文介面，它的模板圖片是從簡體介面截的。助手自己的介面和執行記錄一律是繁體中文，和遊戲語言無關（日誌檔案裡的牌型、知情者等遊戲用語仍以簡體記錄，視窗顯示時會轉成繁體）。
3. **競秘需要 Windows 自帶的、與遊戲語言相同的文字識別（OCR）**：程式不附帶識別模型，用系統 OCR。系統語言和遊戲語言一致時一般已自帶（簡體 Windows 配簡體遊戲，繁體 Windows 配繁體遊戲）；不一致時要先裝一次，用管理員 PowerShell 執行 `Add-WindowsCapability -Online -Name "Language.OCR~~~zh-CN~0.0.1.0"`（繁體是 `zh-TW`）。沒裝時競秘會停下並提示「缺少文字識別語言包」。咖啡工坊不需要。
4. **需要管理員權限**：遊戲以管理員執行，點擊助手也必須是管理員。開啟程式時會彈出一次「您是否要允許此 App 變更您的裝置」，點「是」；點「否」程式不會開啟。
5. **執行時會佔用滑鼠**：遊戲不接受後台點擊，每次點擊會把遊戲短暫切到前台，掛機時沒法正常用電腦。遊戲視窗不能最小化（被別的視窗擋住沒關係）。
6. **首次開啟可能彈出「Windows 已保護您的電腦」**：程式沒有數位簽章，點「其他資訊 → 仍要執行」。
7. 遊戲放在第二塊螢幕上執行未經測試。

## 從原始碼啟動

需要 [uv](https://docs.astral.sh/uv/)（它會按 `uv.lock` 裝好 Python 3.11 和全部依賴，不需要 pip）：

```
uv sync
uv run silverpalace
```

- 程式開啟時就要管理員權限（彈一次 UAC），之後競秘的點擊助手和咖啡腳本都不再彈窗。
- 從原始碼執行時，日誌和進度存在 `%LOCALAPPDATA%\SilverPalace\data`。
- 開始之後如果沒有跑起來，執行記錄裡會寫原因。第一次玩競秘請先手動打完新手教學。
- 兩個腳本不能同時跑。F8 隨時停止。

## 開發

```
uv run pytest                 # 測試
uv run ruff check .           # 檢查
uv run ruff format .          # 格式化
uv build                      # 打 wheel / sdist 到 dist
powershell -ExecutionPolicy Bypass -File build.ps1 -Public   # 在 dist_public 生成 ZIP 和單檔案 EXE
```

執行時依賴只有 `numpy`、`opencv-python-headless`、`pillow`（見 `pyproject.toml`）。不含任何識別模型或機器學習執行庫：文字用 Windows 自帶 OCR，手牌和咖啡介面用模板圖片匹配。

推送 `v<版本號>` 標籤後，GitHub Actions 會測試、打包併發布（`.github/workflows/release.yml`）；版本號只寫在 `pyproject.toml`。

## 主要檔案（`src/silverpalace/`）

- `app.py` 介面，`__main__.py` 入口（`python -m silverpalace [card|clicker|coffee|selftest]`）
- `campaign.py` 選單流程（開局、結算、領獎、換角色）
- `pilot.py` 局內循環（出牌、棄牌、商店）
- `strategy.py` / `advise.py` / `market.py` / `score.py` 決策和計分
- `look.py` 文字識別（Windows OCR，經 `ocr_server.ps1`）、`capture.py` 後台截圖、`recog.py` 手牌識別（`templates/`）
- `clicker.py` 管理員點擊助手（127.0.0.1:47321）
- `coffee.py` 咖啡工坊（介面模板在 `coffee_ui/`）
- `HANDOFF.md` 機制、攻略和交接說明

## 聲明

非官方的個人自動化工具，與遊戲開發商無關。使用前請確認符合遊戲規則，風險自負。MIT 許可。


### 發佈包檢查

`build.ps1` 用 `uv.lock` 鎖定的環境打包，移除 OpenCV 可選的影片解碼庫，並執行打包後程序的自檢（各部分能匯入、模板和 OCR 腳本齊全）。`-Public` 還會檢查發行包：不得含模型檔案（`.onnx`、`.pt`、`.npz`）、機器學習執行庫或開發工具，並校驗 ZIP、EXE 的壓縮資料。任一檢查失敗都會停止構建。
