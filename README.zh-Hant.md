# LocalMetaClean

**分享之前，先檢查並移除檔案裡的元資料——全部都在你的電腦上完成。**

[![CI](https://github.com/alanchan20121201-prog/LocalMetaClean/actions/workflows/ci.yml/badge.svg)](https://github.com/alanchan20121201-prog/LocalMetaClean/actions/workflows/ci.yml)
[![Release](https://github.com/alanchan20121201-prog/LocalMetaClean/actions/workflows/release.yml/badge.svg)](https://github.com/alanchan20121201-prog/LocalMetaClean/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

LocalMetaClean 是一套免費、開源（MIT）的工具，可在 Windows 以及任何安裝了 Python 的
系統上執行。它會顯示 JPG、PNG、WebP 與 PDF 檔案裡看不見的元資料、標出隱私風險，並
另存一份清理後的副本，原始檔案完全不動。它不上傳檔案、不連線網路，也不收集任何
個人資料。

English documentation: [README.md](README.md)

## LocalMetaClean 是什麼？

相片裡帶著 GPS 座標、相機序號、拍攝時間，有時還有擁有者姓名。PDF 裡帶著作者、產生
檔案的軟體、公司自訂欄位、XMP 封包，經過多次編輯後，還可能留有可以被還原的舊版修訂
記錄。LocalMetaClean 讓這一層看不見的資料現形，並提供一個步驟，在把檔案傳到聊天群組、
學校入口網站、客戶或共用空間之前把它清除。

本專案有兩個介面，共用同一套引擎：

- 命令列介面（`cli/main.py`），以標準庫 `argparse` 實作，適合單一檔案與整個資料夾
  的批次處理。
- Tkinter 桌面視窗（`gui/app.py`），提供選取檔案與資料夾、選用的拖放功能
  （`tkinterdnd2`）、以顏色標示風險的元資料表格，以及語言選項。它可以打包成單一
  Windows 可執行檔。

版本狀態：**v0.1.0** 推出核心引擎與命令列介面。**v0.2.0** 加入桌面圖形介面、
PyInstaller 打包設定與標籤觸發的發佈流程。詳見 [CHANGELOG.md](CHANGELOG.md)。

## 隱私承諾

- **100% 本機處理。** 檔案只在這台電腦上開啟、檢查與改寫，不會上傳任何內容。
- **不連網。** 應用程式程式碼中沒有任何 HTTP 用戶端、socket 程式碼或 URL。單元測試
  （`tests/test_no_network.py`）會掃描應用程式原始碼中的網路匯入與網址。
- **沒有帳號、沒有遙測、沒有廣告、沒有 AI API。** 不檢查更新、不計算使用次數、也不
  回傳當機報告。
- **原始檔案絕不修改。** 清理一律寫出新檔 `<name>_clean<ext>`（若同名檔案已存在，
  會加上編號）。
- 隱私聲明同時顯示在圖形介面頂端，以及命令列 `--help` 的結尾。

## 支援格式與元資料涵蓋範圍

輸入副檔名：`.jpg`、`.jpeg`、`.png`、`.webp`、`.pdf`（不分大小寫）。檔案內容必須與
副檔名相符；把 PNG 重新命名成 `.jpg` 會被拒絕並顯示清楚的錯誤。HEIC、GIF、TIFF、
BMP、Office 文件、影片或 RAW 等其他格式一律視為不支援。

會讀取並顯示的圖片元資料（JPG、PNG、WebP）：

| 類別 | 欄位 |
| --- | --- |
| 位置 | GPS 緯度與經度、GPS 海拔、GPS 日期與時間（UTC）、GPS 處理方式 |
| 時間 | 拍攝日期（`DateTimeOriginal`）、數位化日期、檔案變更日期（`DateTime`） |
| 裝置 | 相機製造商與型號、鏡頭製造商與型號、主機電腦、MakerNote（位元組數） |
| 身分 | 作者（`Artist`）、相機擁有者名稱、相機序號、鏡頭序號、圖片唯一識別碼、Windows XP 作者標籤 |
| 文字 | 圖片描述、使用者註解、著作權、軟體、Windows XP 標題／註解／關鍵字／主旨 |
| PNG 文字區塊 | `Author`／`Artist`、`Copyright`、`Software`；其他所有文字鍵合併為「其他 PNG 文字欄位」 |
| 其他容器 | JPEG 註解（COM 區段）、內嵌 XMP 封包的存在與大小、ICC 色彩描述檔大小 |
| 其他全部 | 未列在上面的非技術性 EXIF 標籤會合併為「其他 EXIF 欄位」 |

會讀取並顯示的 PDF 元資料：

| 類別 | 欄位 |
| --- | --- |
| 文件資訊（`/Info`） | 標題、作者、主旨、關鍵字、建立應用程式、產生應用程式、建立日期、修改日期、Trapped |
| 自訂資訊 | 其他任何 `/Info` 項目（例如 `/Company`）合併為「自訂文件資訊欄位」 |
| XMP | 文件目錄層級的 XMP 封包（目錄上的 `/Metadata`），以位元組數表示 |
| 頁面 XMP | 帶有自己 `/Metadata` XMP 封包的頁面數 |
| 修訂記錄 | 是否存在增量更新區段（trailer 的 `/Prev`），並以檔案中 `%%EOF` 標記的數量回報 |
| 應用程式私有資料 | 目錄與頁面上的 `/PieceInfo` 項目數 |

## 風險等級

每個顯示的欄位都會被標上三種等級之一：

- **高** — GPS 座標與海拔、作者（含 Windows XP 作者標籤）、相機擁有者名稱、相機與
  鏡頭序號、圖片唯一識別碼、內嵌圖片 XMP、PNG 作者、PDF 作者、自訂 PDF 資訊欄位、
  文件與頁面 XMP、增量修訂記錄、`/PieceInfo`。
- **中** — 相機與鏡頭製造商／型號、所有顯示的日期、圖片描述、使用者註解、著作權、
  MakerNote、主機電腦、其他 XP 標籤、「其他」EXIF 與 PNG 文字欄位、PDF 標題、
  主旨、關鍵字、建立日期與修改日期。
- **低** — 軟體欄位、GPS 處理方式、ICC 色彩描述檔（清除後保留）、PDF 建立應用程式、
  產生應用程式與 Trapped。

命令列會印出 `[高]`、`[中]`、`[低]` 標籤，並在支援的終端機加上 ANSI 顏色
（`--no-color` 可停用；也會尊重 `NO_COLOR` 環境變數）。圖形介面以粗體紅字顯示高風險
列、橘色顯示中風險列，並在檔案清單中顯示該檔的最高風險等級。

## 清除會做什麼（以及不會做什麼）

清除會寫出新檔；原始檔案只以唯讀方式開啟，測試中也驗證原始檔案逐位元組不變。寫出
之後會再次檢查輸出檔，結果會列出**已移除欄位**、**保留欄位**與警告代碼。

- **JPEG**：解碼像素後在無元資料的情況下重新編碼，不寫入 EXIF、XMP 與 COM 區段。
  若有 EXIF 方向標籤，會先套用到像素上，因此圖片維持正確的旋轉方向而不需要標籤。
  沿用原始 JPEG 的量化表與子取樣（Pillow 的 `quality="keep"`），並保留 ICC 色彩
  描述檔與 DPI 值。
- **PNG**：移除所有文字區塊（含 XMP）與 eXIf 資料。保留 Alpha 透明度；含透明色的
  調色盤圖片與色鍵透明會轉成 RGBA／LA，外觀維持不變。保留 ICC 色彩描述檔與 DPI。
- **WebP**：移除 EXIF 與 XMP。無失真檔（VP8L）仍以無失真方式儲存；有失真檔以品質
  95 重新編碼。保留 ICC 色彩描述檔。
- **PDF**：以 pypdf 複製整份文件（頁面、書籤目錄與文件結構會一併保留），再移除整個
  `/Info` 字典、目錄的 `/Metadata` 與 `/PieceInfo`、頁面的 `/Metadata`、
  `/PieceInfo`、`/LastModified`，以及註解的 `/Metadata`、`/PieceInfo`。結果寫成全新
  檔案，先前的增量修訂因此被捨棄。此路徑下 pypdf 不會自行加入 Producer 項目。

可能出現的警告：`jpeg_reencoded`、`webp_reencoded`、`icc_profile_retained`、
`pdf_rewritten`，在命令列與圖形介面中都有對應的本地化文字。

清除**不會**：改變圖片尺寸（套用旋轉方向除外）、轉換格式、把壓縮當成功能、編輯文件
內容，或改動原始檔案。

## 限制與免責聲明

這一節刻意寫得明確。**LocalMetaClean 不宣稱符合任何隱私法規，也不保證已移除所有
可能的元資料。** 它移除上表所列的欄位，並在輸出檔上驗證這些欄位確實消失。0.2.0 版
已知的限制如下：

- **未逐一列出但會被移除**：技術性 EXIF 標籤（方向、解析度、曝光設定等）會被圖片
  清理器移除，但不會顯示在檢查表格中。XMP 封包會整體偵測並移除，但不會解析或顯示
  其中的建立者、歷史、權利等內部屬性。ICC 色彩描述檔是刻意保留的，因為它描述的是
  顏色，不是個人。
- **PDF 中文件目錄、頁面與註解以外的物件上的 EXIF／XMP**（例如字型層級的
  `/Metadata` 串流）不在檢查或特別剝除之列。內嵌檔案／附件、表單欄位、圖層與
  JavaScript 都不會被檢視，本身也可能帶有元資料。
- **數位簽章**：重寫 PDF 會使既有簽章失效。有密碼保護的 PDF 會被拒絕；使用者密碼
  為空的加密 PDF，只有在已安裝的 pypdf 相依套件支援該加密方式時才會被解密處理
  （AES 加密的 PDF 需要選用的 `cryptography` 套件，執行檔並未內附）。
- **修訂記錄偵測**依賴 trailer 的 `/Prev` 項目，回報的區段數量是以檔案中的 `%%EOF`
  標記數推估的啟發式結果。
- **JPEG 與有失真 WebP 的圖片重新編碼必然有損**，即使視覺品質已盡量維持在 Pillow
  允許的高水準。檔案大小可能改變。動畫 PNG 與動畫 WebP 會被拒絕，不會被清理。
- **不支援的格式**：HEIC、AVIF、GIF、TIFF、BMP、RAW、SVG、Office 文件、影片、音訊，
  以及 JPG／PNG／WebP／PDF 以外的一切。本工具不是通用的元資料編輯器。
- **元資料被清掉不等於內容安全**：相片或 PDF 中看得見的文字、浮水印、像素本身，
  以及之後由網站或聊天軟體加上去的元資料，都不在本工具的處理範圍。
- 非常大的圖片可能觸及 Pillow 的解壓縮炸彈上限而被回報為無法讀取。副檔名與內容
  不符的檔案會被拒絕。
- `--json` 輸出與本地化文字按現狀提供；本專案由志工維護，不提供任何保證（見
  [LICENSE](LICENSE)）。

如果你需要正式的法規遵循聲明或鑑識級的刪除保證，請不要依賴本工具，應諮詢合適的
專業人士。

## 需求與安裝

- Python **3.11 或更新版本**。
- 圖片處理：[Pillow](https://python-pillow.org/) 10 或更新版本。
- PDF 處理：[pypdf](https://pypdf.readthedocs.io/) 5 或更新版本。
- 圖形介面需要 Tkinter（Windows 與 macOS 官方 Python 安裝程式已內含；
  Debian／Ubuntu 請安裝 `python3-tk`）。
- 選用：`tkinterdnd2` 以支援拖放。

從原始碼目錄安裝：

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
python -m pip install -e ".[dev]"      # 執行環境 + pytest + ruff
python -m pip install -e ".[gui]"      # 選用：圖形介面拖放功能
```

也可以執行 `python -m pip install -r requirements-dev.txt`。發佈頁面上的 Windows
可執行檔完全不需要安裝 Python。

## 命令列用法

在原始碼目錄下以 `python -m cli.main` 執行，或在 `pip install -e .` 之後使用
`localmetaclean` 指令。

```bash
python -m cli.main inspect photo.jpg
python -m cli.main inspect ./photos report.pdf --recursive
python -m cli.main clean photo.jpg -o ./cleaned
python -m cli.main clean ./photos -o ./cleaned --recursive --lang zh-Hant
python -m cli.main inspect photo.jpg --json
```

兩個子命令共用的選項：

| 選項 | 意義 |
| --- | --- |
| `--lang auto\|en\|zh-Hant\|zh-Hans\|ja` | 介面語言；預設 `auto`（系統語言） |
| `--json` | 輸出穩定的英文鍵值 JSON，供程式使用 |
| `--recursive` | 遞迴搜尋資料夾 |
| `--no-color` | 停用 ANSI 顏色（僅在支援顏色的終端機生效） |

`clean` 另外需要 `-o/--output-dir`，並接受 `--overwrite`（覆寫既有的
`<name>_clean<ext>`，不另加編號）。輸出檔名為 `<stem>_clean<suffix>`；若已存在，會
依序加上 `_1`、`_2`……

人類可讀輸出範例：

```text
檔案：photo.jpg
類型：JPEG 圖片
風險：高——高 4 項、中 5 項、低 2 項
  [高] GPS 位置（緯度、經度）：25.033333, 121.500000
  [高] 作者 (Artist)：Alice
  ...
已另存至：cleaned/photo_clean.jpg
原始檔案未變更：photo.jpg
已移除欄位：10
保留欄位：1
  [低] ICC 色彩描述檔（位元組，清除後保留）：3144
警告：
  - JPEG 影像資料已依原始量化表重新編碼；EXIF、XMP 與註解已移除。
```

結束代碼：`0` 全部處理成功；`1` 至少一個檔案失敗，或找不到支援的檔案；`2` 用法
錯誤（包含不支援的 `--lang` 值）。

## 桌面圖形介面

從原始碼目錄啟動：

```bash
python -m gui.app
# 或
python localmetaclean_gui.py
```

或直接雙擊 `LocalMetaClean.exe`（見下方建置章節）。視窗上方有隱私聲明橫幅，左側是
檔案清單，右側是元資料表格。使用**加入檔案…**（可多選）或**加入資料夾…**（資料夾
會遞迴展開為支援的檔案）；若建置時包含 `tkinterdnd2`，也可以把檔案或資料夾拖進
視窗。選取檔案後會立即檢查，列出欄位名稱、內容與風險等級；高風險列以粗體紅字顯示。
**清除並另存…** 會詢問輸出資料夾，以與命令列相同的 core API 清理清單中的所有檔案，
把每個檔案的摘要（已移除欄位、保留欄位、警告）追加到「結果」記錄區，並顯示完成
對話框。無法讀取的檔案會顯示本地化的錯誤訊息，而不是堆疊追蹤。

右上角的語言選項提供**自動（系統語言）**、English、繁體中文、简体中文與日本語，
預設為「自動」。切換後視窗文字會立即以新語言重建，不會重新處理檔案。

## 語言與回退規則

所有使用者可見文字只存在於 `locales/en.json`、`locales/zh-Hant.json`、
`locales/zh-Hans.json` 與 `locales/ja.json`。Python 程式碼中不硬編碼任何顯示
文案。偵測完全在本機進行：環境變數（`LANGUAGE`、`LC_ALL`、`LC_MESSAGES`、
`LANG`）、Windows 介面語言的 LCID（`GetUserDefaultUILanguage`）與作業系統地區設定。

解析規則：

1. 明確指定的語言若目錄**完整**就採用；不完整時整個介面回退英文。
2. `auto` 依序嘗試系統標籤：先精確比對（`zh-Hant`、`zh-Hans`），再比對主要語言：
   `ja-JP` → `ja`、`zh-TW`／`zh-HK`／`zh-MO` → `zh-Hant`、`zh-CN`／`zh-SG` →
   `zh-Hans`、`en-GB` → `en`。沒有地區或文字子標籤的單獨 `zh` 會解析為
   `zh-Hans`，這是專案明文記載的慣例。
3. 若沒有任何標籤對應到支援的語言，使用英文。
4. 完整性會相對於 `en.json` 逐鍵檢查，包含 `{placeholder}` 名稱。只要有一個鍵
   缺少、為空或佔位符不同，**整個**語言就回退英文，絕不會顯示半翻譯的介面。

測試涵蓋 `ja-JP` → `ja`、`zh-TW` → `zh-Hant`、`zh-CN` → `zh-Hans`、不支援的語言
→ `en`，以及刻意破壞 `ja.json` 後整個介面回退英文。

## 測試與持續整合

```bash
python -m pytest
ruff check .
```

測試會在暫存資料夾中自行產生 JPEG、PNG、WebP 與 PDF 樣本（不提交二進位測試檔）。
涵蓋 EXIF／GPS 的讀取與清除、PNG 文字與 Alpha 透明、WebP 無失真處理、PDF 的
`/Info`／XMP／頁面 XMP／`/PieceInfo`／增量更新、錯誤情況（不支援格式、副檔名與
內容不符、損壞檔案、動畫圖片、加密 PDF、找不到檔案）、輸出命名、各語言模式的
命令列、Tk 下的圖形介面行為、語言回退矩陣，以及不匯入網路模組。沒有 Tkinter 或
沒有顯示環境時，圖形介面測試會自動略過；無頭 Linux 上請執行
`xvfb-run -a python -m pytest`。

GitHub Actions（`.github/workflows/ci.yml`）會執行 `ruff check .` 與 pytest 矩陣：
Ubuntu 的 Python 3.11、3.12、3.13（在 `xvfb-run` 下），以及 Windows 的 Python 3.12。

## 建置 Windows 可執行檔

在已安裝 Python 3.11+ 的 Windows 10／11 上：

```bat
python -m pip install -e ".[build,gui]"
pyinstaller --noconfirm --clean packaging\LocalMetaClean.spec
```

或雙擊 `packaging\build_windows.bat`，它會執行同樣的指令。產物是單一檔案
`dist\LocalMetaClean.exe`，`locales/` 資料夾已內嵌其中；只有建置環境已安裝
`tkinterdnd2` 時才會一併打包（含其 tkdnd 原生程式庫）。執行檔是視窗程式（沒有
主控台），並帶有 `packaging/version_info.txt` 的版本資源。

發佈已自動化：推送如 `v0.2.0` 的標籤會觸發 `.github/workflows/release.yml`，執行
測試、在 `windows-latest` 上建置 `LocalMetaClean.exe`，並連同自動產生的原始碼封存檔
一起附加到 GitHub Release。標籤、`pyproject.toml`、`core/__init__.py` 與
`packaging/version_info.txt` 的版本必須一致。在真正的 Windows 10／11 機器上建置與
手動測試，是 [CONTRIBUTING.md](CONTRIBUTING.md) 發佈檢查清單的一部分。

## 專案結構

```text
LocalMetaClean/
├── .github/workflows/ci.yml          Ubuntu 與 Windows 的 lint + test
├── .github/workflows/release.yml     標籤 -> 建置 .exe -> GitHub Release
├── core/                             純引擎，不依賴任何介面
│   ├── api.py                        inspect_file、clean_file、輸出名稱、路徑展開
│   ├── exif.py                       EXIF 標籤解碼（GPS、擁有者、XP 標籤…）
│   ├── image.py                      以 Pillow 實作的圖片讀取與清理
│   ├── pdf.py                        以 pypdf 實作的 PDF 讀取與清理
│   ├── risk.py                       欄位 -> 風險等級對照表
│   ├── models.py                     MetadataItem、Inspection、CleanResult、RiskSummary
│   ├── errors.py                     具有穩定代碼的錯誤階層
│   ├── formats.py                    支援的副檔名
│   ├── i18n.py                       語言資源載入、語言比對、回退規則
│   └── messages.py                   本地化的呈現輔助函式
├── cli/main.py                       argparse 命令列（`inspect`、`clean`）
├── gui/app.py                        Tkinter 視窗（另有 `localmetaclean_gui.py` 啟動器）
├── locales/en.json、zh-Hant.json、zh-Hans.json、ja.json
├── tests/                            pytest 測試套件（以 core 為主）
├── packaging/LocalMetaClean.spec     PyInstaller 單檔 spec
├── packaging/version_info.txt        Windows 版本資源
├── packaging/build_windows.bat       一行指令完成 Windows 建置
├── docs/why-localmetaclean.md        背景短文（另有繁體中文版）
├── README.md、README.zh-Hant.md
├── CONTRIBUTING.md、CHANGELOG.md、LICENSE
└── pyproject.toml、requirements.txt、requirements-dev.txt
```

## 貢獻與版本規則

歡迎貢獻：錯誤回報、翻譯、新的元資料欄位與測試改善。請先閱讀
[CONTRIBUTING.md](CONTRIBUTING.md)，其中說明硬性規則（英文識別字與提交訊息、所有
介面文字放在語言檔、不得有網路程式碼、只接受完整翻譯）、如何新增欄位與如何新增
語言。變更記錄於 [CHANGELOG.md](CHANGELOG.md)，遵循 Keep a Changelog 與語意化
版本。簡要來說：

- 修正與小型功能以 `0.2.x` 發佈。
- 新的元資料涵蓋範圍或介面功能放入次版本（`0.3.0`）。
- 1.0 版保留給穩定的命令列／圖形介面契約與經過檢視的元資料涵蓋清單。

## 授權

LocalMetaClean 以 [MIT 授權](LICENSE) 釋出。只要保留著作權聲明與授權聲明，你可以
使用、複製、修改與再散布，包含商業用途。本軟體按「現狀」提供，不附任何保證；完整
條文請見 LICENSE 檔案。
