# MEAPP 自動化 AI 探索測試使用指南（開發者 / Agent 專用）

本文件說明如何使用 `c24712003/mobile-agent-testers`（本機路徑 `/Users/andy/Documents/projects/Etubel/MEAPP/mobile-agent-testers`）對 **Etubel MEAPP**（Android Capacitor App）執行多語系、多裝置的 AI 探索式 UI/UX 測試。

---

## 1. 架構與安全重點
- **執行引擎**：GitHub Actions（Ubuntu Android Emulator）+ **GitHub Copilot CLI**（`@github/copilot`），預設使用微軟 **`mai-code-2`** 模型（每台手機約消耗 **1 Premium Request**，精度高且比 `claude-sonnet-4.6` 的 9x 便宜 9 倍）。
- **加密與隱私**：所有 APK、build log、截圖與 Bug 報告在 GitHub runner 上都會以 `results_public.pem` 公鑰加密後才上傳；只有本機私鑰 `~/.mobile-agent-testers/c24712003_mobile-agent-testers.pem` 能解密。
- **必要 Secrets**（已設於 `c24712003/mobile-agent-testers`）：
  - `COPILOT_GITHUB_TOKEN`：含 `Copilot Requests` 權限的 Fine-grained PAT。
  - `SOURCE_REPO_TOKEN`：對 `Etubel/MEAPP` 有 `Contents: Read-only` 權限的 PAT。
  - `ARTIFACT_PASSPHRASE`：APK artifact 加密金鑰。

> ⚠️ **注意**：請勿直接點 GitHub Actions 裡的 `Agent testers` 預設 Run workflow（那會跑 demo-app 與 9x 倍率模型）。請一律使用 **`MEAPP testers (zh-TW / zh-CN)`** 或 **`scripts/run_meapp.sh`**。

---

## 2. 如何觸發測試（兩種方式）

### 方式 A：GitHub 網頁一鍵觸發（最直覺）
1. 打開 `https://github.com/c24712003/mobile-agent-testers/actions/workflows/meapp-testers.yml`
2. 點擊右側綠色 **Run workflow**
3. 填入欄位（皆已有安全預設值）：
   - **`ref`**：要測的 `Etubel/MEAPP` 分支名稱（例如 `fix/mobile-edit-keyboard-dock`；留空則測 `main`）
   - **`android_personas`**：預設 6 台繁/簡中 Android（見下表）
   - **`model`**：預設 `mai-code-2`（1x 點數）；想極致省點數可選 `auto`（約 0.33x）
4. 點 **Run workflow**，進度連結會顯示在 Job Summary 中。

### 方式 B：終端機 / AI Agent 指令（推薦自動化使用）
```bash
cd /Users/andy/Documents/projects/Etubel/MEAPP/mobile-agent-testers

# 1. 測預設 main 分支（6 台繁/簡中，共 6 Premium Requests）
bash scripts/run_meapp.sh

# 2. 測指定開發分支（請先確認該分支已 git push 到 origin）
bash scripts/run_meapp.sh --ref fix/mobile-edit-keyboard-dock

# 3. 只跑部分角色（例如繁中標準 + 簡中標準，共 2 Premium Requests）
bash scripts/run_meapp.sh --ref <branch> --personas meapp_tw_std,meapp_cn_std

# 4. 改用更省點數的 auto 模型（每台約 0.33 Premium Request）
bash scripts/run_meapp.sh --ref <branch> --model auto
```

---

## 3. 內建 MEAPP 繁/簡中測試角色（`personas.json`）

| Persona ID | 語系 | 裝置與設定 | 主要檢查重點 |
|---|---|---|---|
| `meapp_tw_std` | 繁中 `zh-TW` | Pixel 7, Android 14, 1.0x 淺色 | 完整多段落編輯、字號/段落長度/字距、存檔 |
| `meapp_tw_large` | 繁中 `zh-TW` | Nexus 5 小螢幕, 1.5x 大字體 + 高對比 | 大字體截斷、右側裁切、鍵盤遮擋、按鈕過小 |
| `meapp_tw_dark` | 繁中 `zh-TW` | Pixel 7, Android 14, 深色模式 | 深色模式對比度、圖示可讀性、語系漏翻 |
| `meapp_cn_std` | 簡中 `zh-CN` | Pixel 6, Android 13, 1.0x 淺色 | 簡中翻譯完整度（抓繁簡混雜/英文殘留）與編輯流程 |
| `meapp_cn_large` | 簡中 `zh-CN` | Nexus 5 小螢幕, 1.5x 大字體 + 深色 | 簡中大字體 + 深色模式破版與遮擋 |
| `meapp_tw_tablet` | 繁中 `zh-TW` | Pixel Tablet, Android 14 | 平板寬螢幕工具列、下拉選單錨點與彈窗版面 |

> 任務說明書位於 `briefs/meapp.md`：已明確排除「無登入/帳號功能」與「模擬器無實體藍牙印表機」，並要求以繁體中文輸出報告。

---

## 4. 查看進度、解密報告與截圖

```bash
cd /Users/andy/Documents/projects/Etubel/MEAPP/mobile-agent-testers

# 1. 查詢最新一次 Agent testers 的 Run ID 與狀態
gh run list -R c24712003/mobile-agent-testers --workflow agent-testers.yml -L 5

# 2. 即時監控執行進度
gh run watch <RUN_ID> -R c24712003/mobile-agent-testers

# 3. 跑完後下載並自動用本機私鑰解密（產出至 runs/<RUN_ID>/）
bash scripts/collect.sh <RUN_ID>

# 4. 檢視文字總表與單台詳細報告
cat runs/<RUN_ID>/SUMMARY.md
cat runs/<RUN_ID>/meapp_tw_std/results/meapp_tw_std/report.md

# 5. 開啟本地視覺化 Dashboard（瀏覽器看所有截圖與探索路徑）
python3 scripts/dashboard.py runs/<RUN_ID>
```

---

## 5. 給 AI Agent 的快速執行規範（Agent Cheat Sheet）
當使用者要求「幫我跑一次 AI 手機測試」或「幫我看最新測試結果」時，Agent 應依循以下規則：
1. **確認分支已推送**：先在 `/Users/andy/Documents/projects/Etubel/MEAPP/MEAPP` 檢查 `git branch --show-current` 與遠端同步狀態，觸發時務必帶上 `--ref <目前分支>`，避免誤測舊的 `main`。
2. **使用正確腳本與模型**：一律呼叫 `bash scripts/run_meapp.sh`（預設 `mai-code-2`），**禁止**使用 `claude-sonnet-4.6`（9x 點數）或直接無參數觸發 `agent-testers.yml`。
3. **解密與讀取報告**：執行 `bash scripts/collect.sh <RUN_ID>` 後，讀取 `runs/<RUN_ID>/SUMMARY.md` 與各角色的 `report.md` 及對應截圖 PNG，向使用者回報去重後的重點問題（優先列出閃退、輸入資料遺失、鍵盤遮擋、裁切跑版、繁簡混雜）。
4. **Build 失敗排錯**：若 `build-android` 失敗，`collect.sh` 不會下載 build log，請用 `gh run download <RUN_ID> -R c24712003/mobile-agent-testers -D /tmp/run-<RUN_ID>` 並以本機私鑰（`rsa_padding_mode:oaep`）解密 `build-log-android.key.bin` + `build-log-android.tgz.enc` 查看 `results/build-android.log`。
