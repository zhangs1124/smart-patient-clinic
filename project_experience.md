# 🏥 智慧病人互動與臨床問診系統 - 開發經驗與架構手冊 (UTF-8 BOM)

本文件整理了「智慧病人與臨床問診系統」網頁版及其命令行的開發歷程、系統架構、遇到的核心坑點與解決方案，以便新專案或接手開發者能快速理解並無縫銜接。

---

## 🌎 系統架構與檔案清單

本專案是一個基於 **FastAPI 後端 + Vanilla JS/CSS 前端 SPA (單頁應用)** 的智慧問診教學系統。主要由以下核心檔案組成：

### 1. 後端與業務邏輯
*   **[web_app.py](file:///d:/project/Dify/project/web_app.py)** (FastAPI 服務進入點)：
    *   提供 `/api/session/start`、`/api/chat`、`/api/session/end` 等 RESTful 接口。
    *   負責記憶體內的會話 (Session) 管理、串接 Mistral API 大模型進行對話。
    *   呼稱 `symptom_analyzer.py` 進行即時分析，呼叫 `tutor_agent.py` 進行最終診斷書評核。
*   **[smart_patient.py](file:///d:/project/Dify/project/smart_patient.py)** (命令行測試版)：
    *   原先的問診終端機介面，經修復後可進行標準 stdin/stdout 問診，並在結束時將評核報告儲存至獨立的 Session 日誌中。
*   **[symptom_analyzer.py](file:///d:/project/Dify/project/symptom_analyzer.py)** (症狀分析模組)：
    *   利用大模型從患者的簡短回答中提取結構化 JSON（如疼痛部位、疼痛評分、發燒與否等）。
    *   同時依據提取結果產生 AI 臨床導師的即時問診建議。
*   **[tutor_agent.py](file:///d:/project/Dify/project/tutor_agent.py)** (診斷書評估模組)：
    *   在會話結束時，根據醫師的診斷與處置計畫，結合對話歷史及症狀分析，生成百分制評核報告與改進建議。

### 2. 前端介面 (SPA)
位於 `static/` 目錄下，採用高品質 **Glassmorphism (毛玻璃) 暗色美學** 設計：
*   **[static/index.html](file:///d:/project/Dify/project/static/index.html)**：首頁結構。三欄式 Dashboard 版面，包含生理監測儀、問診聊天室、導師即時建議與已確定病狀清單。
*   **[static/style.css](file:///d:/project/Dify/project/static/style.css)**：樣式系統。包含疼痛分數漸層、心電圖 (EKG) Loading 動畫、Toggle 切換滑塊與彈窗縮放動畫。
*   **[static/app.js](file:///d:/project/Dify/project/static/app.js)**：前端交互邏輯。管理對話狀態、發送 Fetch 請求、即時刷新生理監測數值，並動態將 Markdown 評審報告轉譯為 HTML 卡片呈現。

---

## ⚠️ 開發重要坑點與解決方案 (新專案必看)

### 1. Windows 環境下的字元編碼地獄 (CP950 / UTF-8-BOM)
*   **問題**：在 Windows 環境中，系統預設編碼通常為 `cp950`。這會導致三個致命問題：
    1.  命令行版 `smart_patient.py` 透過管道重導向輸入測試檔時，會拋出 cp950 解碼錯誤。
    2.  FastAPI 的靜態服務在傳輸 `app.js` 或 `style.css` 時，瀏覽器會將 UTF-8 中的中文註解誤用 `cp950` 解讀，產生 `Invalid or unexpected token` 的語法錯誤而無法載入腳本。
    3.  寫入日誌時，若不加 BOM 標頭，中文在 Windows 記事本開啟時會顯示為亂碼。
*   **解決方案**：
    1.  **檔案編碼**：所有新增與修改的代碼檔案 **必須使用 UTF-8-BOM** 編碼儲存。
    2.  **強制輸入輸出解碼**：在 Python 程式開頭加上：
        ```python
        import sys
        if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
        if hasattr(sys.stdin, 'reconfigure'): sys.stdin.reconfigure(encoding='utf-8-sig')
        ```
    3.  **瀏覽器解碼設定**：在 HTML 引入腳本時，**必須明確宣告編碼屬性**：
        ```html
        <script src="app.js" charset="utf-8"></script>
        ```
    4.  **檔案寫入**：寫入日誌時使用 `encoding='utf-8-sig'`。

### 2. 病患「復讀機/打轉」與「過度防禦」迴避
*   **問題**：問診過程中，有時病患小明會對醫師的病情提問（如「痛了多久」）不斷重複回答最初的抱怨 `（虚弱地）醫生，我肚子好痛...`，或者頻繁觸發對話防禦 `我沒力氣聊這個，你快救我...`。
*   **原因分析**：
    1.  大模型（如 `open-mistral-nemo`）會過度融入「極度痛苦」、「不耐煩」的角色設定，認為「一直喊痛、拒絕回答細節」才是逼真的扮演，進而拒絕配合診斷。
    2.  劇本防禦機制寫著「劇本上沒寫的日常瑣事要防禦」，如果醫生問的句子跟劇本字面不完全一致，模型會誤判為「日常瑣事`而啟動防禦。
    3.  一旦模型在 Turn 1 或 Turn 2 重複了該話語，由於自迴歸 (Autoregressive) 的特性，該句在對話歷史中反覆出現，會導致後續對話完全陷入該複讀循環。
*   **解決方案**：
    1.  **修正提示詞與劇本防禦邊界**：在 `xiaoming_appendicitis.md` 與系統提示中，明確加入「配合指引」與「防禦邊界」：
        ```markdown
        - 配合：雖然感到極度痛苦，但為了自救，當醫師詢問關於「痛了多久、具體部位、吃過什麼、有否發燒/噁心/嘔吐」等病情相關問題時，你必須虛弱且認真地回答劇本中記載的事實細節，絕對不能僅重複痛感或敷衍。
        - 防禦：只有在醫生詢問與你疾病無關、或劇本上完全沒有提及的日常瑣事時（例如：唸什麼系所、同學是誰），才啟動防禦機制。
        ```
    2.  **系統提示防重複限制**：在對話 API 系統 Prompt 最前方，強制追加反重複字句的負向限制規則。

---

## 🎨 前端特色功能實現

### 1. AI 導師即時建議動態更新
*   為符合「針對當時病人回覆產生變化」的要求，前端 `updateTutorSuggestions` 在每次獲得新分析後，**會先將容器清空 (`innerHTML = ''`)**，僅呈現與當前病患回覆相對應的最新導師問診重點，而非無限制累積，防止學生被舊資訊干擾。

### 2. 已確定病狀 (Confirmed Symptoms) 清單與開關
*   **病狀累積**：前端配置了一個 `confirmedSymptoms` 全域狀態物件。隨著問診進行，會自動從 `/api/chat` 回傳的 JSON `analysis` 中，累積非空且確定的症狀資訊（如 `發燒：有發燒`，`腹痛：right lower abdomen (強度: 10/10)`）。
*   **Toggle 控制**：在 suggestions 標頭提供了一個 iOS 風格的滑塊開關 (`#toggleConfirmedSymptoms`)。當取消勾選時，會透過樣式類將 `#confirmedSymptomsSection` 隱藏，完全不干擾對話排版；再次勾選則重新顯示已累積清單，提供極佳的 SPA 體驗。

---

## 🚀 部署與驗證步驟

1.  **啟動服務**：
    確保 `.env` 配置有 `MISTRAL_API_KEY`，然後執行：
    ```powershell
    python web_app.py
    ```
    服務將在 `http://127.0.0.1:8000` 運行。
2.  **自動化測試 (Playwright)**：
    可透過 Playwright 進行 E2E 自動化測試。若在 Windows 底下測試，請特別留意確保瀏覽器載入 `app.js` 的 `charset="utf-8"` 屬性正確，否則將會遇到語法解析超時。

---
> [!IMPORTANT]
> **IDE 整合提醒**：請使用者在修改或新增本手冊及相關網頁檔案後，務必將這些檔案手動或自動加回您的 Visual Studio 專案 (.csproj) 的 `<Content>` 或 `<None>` 標籤中，以確保編譯與發行時能正確打包。
