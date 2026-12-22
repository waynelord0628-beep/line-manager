![LINE 管理後台](docs/banner.svg)

[下載 Windows 版](https://github.com/waynelord0628-beep/line-manager/releases/latest/download/LINE-Manager.exe)　·　[線上閱讀手冊](docs/Guide.md)　·　[下載 PDF](https://github.com/waynelord0628-beep/line-manager/releases/download/v1.0.0/LINE-Manager-Guide.pdf)　·　[發行檔與校驗碼](https://github.com/waynelord0628-beep/line-manager/releases/latest)

## 第一次開啟

1. 下載 `LINE-Manager.exe`，在 Windows x64 執行。想先熟悉畫面，可在檔案所在目錄用 PowerShell 執行 `.\LINE-Manager.exe --demo` 進入離線演練。
2. 使用自己的 LINE 帳號掃碼，選擇主聊天室或子群。先看右上方的聊天室名稱，再載入名單。
3. 用篩選條件縮小範圍，勾選後再核對對象。反白可複製文字，勾選才會納入批次操作。

## 常用操作

| 功能 | 可以做什麼 |
| --- | --- |
| 社群總覽與活躍分析 | 選擇統計區間，查看發言趨勢與活躍成員。可取得的歷史範圍依聊天室而異。 |
| 成員管理 | 依名稱搜尋、核對角色。有權限時可移除社群成員，從子群選人也要確認影響範圍。 |
| 公告中心 | 混選社群、群組和好友，預覽收件人後立即發送或排程。 |
| 社群整理 | 可單獨退出子群。退出主社群時會一併退出所屬子群。 |
| 群組整理 | 一般群組成員的 MID 僅顯示末六碼，搜尋和複製也只使用末六碼。「退出群組」會讓自己的帳號離開。 |
| 好友整理 | 勾選後可複製、刪除或封鎖，送出前請再次核對。 |
| 設定與匯出 | CSV 方便後續整理，橫式 PDF 適合列印。預設存到下載資料夾，可自行改位置。 |

> **公告限制**　50 人以下的一般群組若含機器人，程式會跳過該群並記錄原因，其他收件人照常處理。結果不確定時，請先到聊天室確認，避免重複發送。

## 本機資料

排程需要程式開啟且帳號在線。排程內容、發送紀錄及活動快取保存在 `%LOCALAPPDATA%\LINE-Manager-Stable`。首次啟動不匯入測試紀錄，之後開啟會保留本機資料。請勿分享資料庫、登入畫面或含成員識別碼的報表。

本工具由第三方開發，與 LINE 官方無隸屬關係。僅限操作本人帳號及受授權的聊天室。可在程式內檢查新版，下載後由你決定何時更換執行檔。

## 從原始碼建置

使用 Windows x64、Python 3.14 與 Node.js 24，在專案目錄執行下列指令。

```powershell
python -m pip install -r requirements.txt pyinstaller==6.19.0
npm.cmd ci
npm.cmd test
python build_windows.py
```

輸出檔位於 `dist/LINE-Manager.exe`。若需替換 Qt 元件，可調整相依版本後重新建置。詳見[第三方授權](THIRD-PARTY-NOTICES.txt)。
