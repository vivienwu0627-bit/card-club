# 玩牌俱樂部（網頁版）

PYTHON 程式設計 期末專題：21 點、抽鬼牌。用 Pygame 寫成，再用 pygbag 轉成可以在瀏覽器玩的網頁。

- `main.py`：遊戲程式（網頁版）
- `card/`：卡牌圖片　`UI/`：介面圖片　`music/`：背景音樂（.ogg）　`sounds/`：音效
- `fonts/`：中文字型 jf open 粉圓（jf-openhuninn-2.1，SIL Open Font License）
- `.github/workflows/deploy.yml`：上傳後自動打包並發布到 GitHub Pages

網頁版的玩家記錄存在瀏覽器裡（localStorage），換電腦或清除瀏覽資料後會重新開始。網頁版不能匯入或刪除音樂。

## 背景音樂

網頁版的 3 首背景音樂都是用 Python（numpy）合成的，沒有使用別人的錄音，可以自由使用：

| 曲名 | 來源 |
|---|---|
| 新春到 | 原創曲 |
| 茉莉花（民謠改編） | 江蘇民歌《茉莉花》，傳統民謠（公共領域），旋律重新編曲 |
| 歡樂牌桌 | 原創曲 |

電腦版的背景音樂與網頁版不同。
