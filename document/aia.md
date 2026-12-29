# AIA 向量庫維運交接

## 目錄 (Agenda)
1. [專案說明](#1-專案說明)
2. [意圖判斷與向量庫說明](#2-意圖判斷與向量庫說明)
3. [日常維運](#3-日常維運)
4. [每周維運](#4-每周維運)
5. [每月維運](#5-每月維運)
6. [Prompt 調整與型號替換](#6-prompt-調整與型號替換)
7. [常見作業與問題處理](#7-常見作業與問題處理)
8. [後續代辦事項](#8-後續代辦事項)
9. [相關文件與路徑清單](#9-相關文件與路徑清單)

---

## 1. 專案說明

* **專案目標**：AIA Chatbot 意圖判斷整體流程，維護 AIA 意圖命中率。
* **分工方式**：PM 不定時會提出需要調整的例句，確認例句與意圖後，進行對應處理。
* **專案 Shared Folder**：`\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運`
* **AIA 線上測試 API**：`https://stage-aocc-ai-assistant-asuschat.azurewebsites.net/GPT_Reply`
* **AIA Log 位置**：`CosmosDB -> ASUS AOCC AI Assistant Service -> aocc-cosmosdb -> aocc-ai-assistant`
* **Contact Window**：
  * **PM**：Gloria2 Chen
  * **GTM**：Rita Cho, Vincent Hung

---

## 2. 意圖判斷與向量庫說明

### 2.1 意圖判斷流程
* **流程圖連結**：[[AI Assistant] Flowchart_IntentDetection_edit_Road - Miro](https://miro.com/welcomeonboard/UGhFV2FSdG5HTlYyYmU1RmQ0RllUekNPVWpERUdNWkxhZkd5cDJJclZ2czRWRjVBc1FsRkJXMTRJM3FDT0ZvN3hjRGZCM0VSSTVicnR1MTR4ZXpSeUYzRFBTYWY5S2VwZjRwTHJlYzJ0eVc1dTFlVHU1ejRlQVBsVmtEeTNGMVByVmtkMG5hNDA3dVlncnBvRVB2ZXBnPT0hdjE=?share_link_id=151389901953)
* 整體架構包含：
  1. `user_input` 處理（Guardrail Content Policy、Translation、Merge Input、Model Replace）
  2. 意圖判斷功能（`vector_search`、`keyword_search`、`gpt判斷`、`user_info` 資訊萃取）
  3. 意圖邏輯篩選與採用 GPT 意圖情境
  4. 意圖後處理（合併意圖、`complaint-intent` 與 `competitor-product-comparison` 判斷）

### 2.2 意圖向量庫說明
* **Storage**：Azure Redis
* **向量庫 API 文件**：[Notion - Online Redis info](https://www.notion.so/Online-Redis-info-109a6912a8284c499b04ee395fa4ff8b)
* **搜尋向量庫 API**：`https://aocc-stage-vector-searching.azurewebsites.net/faq/v2/faqSearch`

| version | hide | description | operator | Redis | Site |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 5.0 | 999 | 技術支援向量 (Question) - web | all | | |
| 4.0 | 0 | 技術支援向量 (Basic) | mufong | all | all |
| 4.0 | 999 | 技術支援向量 (Question) | mufong | tw | global |
| 4.0 | 2000 | productline mapping | mufong | tw | global |
| 4.0 | 2001 | brand mapping | mufong | tw | global |
| 4.2 | 2002 | 提示句 (Hint) 向量 | mufong | tw | tw |
| **5.0** | **1000-1999** | **AI Assistant 意圖向量** | **jasmine** | **all** | **all** |
| **5.1** | **3001-3012** | **細分意圖** | **jasmine** | **all** | **all** |
| **6.0** | **1000-1999** | **型號汰換** | **jasmine** | **all** | **all** |

### 2.3 意圖向量庫門檻
* **Embedding Model**：`text-embedding-3-large`, `dim=256`

| 流程 | 項目 | 參數 | 門檻 |
| :--- | :--- | :--- | :--- |
| **一般意圖判斷流程** | 向量搜尋 | `self.service_threshold` | `0.82` |
| | 技術支援 | `self.ts_threshold` | `0.78` |
| | Tech hint | - | `0.9` |
| | Tech 產品線追問 | - | `0.92` |
| | 細分意圖 | `self.specific_threshold` | `0.92` |
| | 意圖為技術支援，但轉真人 | `self.faq_threshold` | `0.6` |
| | 高頻詞搜尋 | `self.keyword_threshold` | `X` |
| | 型號替換 | `self.replace_threshold` | `0.9` |
| **特殊條件下意圖改變** | competitor-product-comparison | - | `0.9` |
| | complaint-intent (一般意圖) | - | `0.78` |
| | complaint-intent (技術支援) | - | `0.9` |
| | 連續問句 | - | `0.9` |

---

## 3. 日常維運

### 3.1 新增向量
* **讀取位置**：`/docs/AIA加入向量庫.xlsx`
* **必填欄位**：`user_input`、`intent_id`、`version`、`finish`、`replace_sen` (`version=6` 必填)
* **執行紀錄**：`\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運\vector_lib\vector_record.xlsx`
* **執行程式**：`add_pkl.py`
* **程式內容**：添加 `intent_mapping` 資訊 -> 分配 id -> 翻譯與打向量 -> 調整欄位 -> 計算相似度 -> 上傳 redis 與 pickle
* **執行方式 / 排程 / 負責人**：本地執行 / 不定時 / Hopper

### 3.2 修改向量
* **讀取位置**：`/docs/AIA向量庫修改.xlsx`
* **必填欄位**：`user_input`、`intent_id`、`version`、`finish`、`replace_sen` (`version=6` 必填)
* **執行紀錄**：`\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運\vector_lib\vector_record.xlsx`
* **執行程式**：`change_pkl.py`
* **程式內容**：讀取向量庫資料 -> 刪除向量 -> 新增向量
* **執行方式 / 排程 / 負責人**：本地執行 / 不定時 / Hopper

### 3.3 刪除向量
* **讀取位置**：`/docs/AIA向量庫刪除.xlsx`
* **必填欄位**：`user_input`、`version`、`finish`、`replace_sen` (`version=6` 必填)
* **執行紀錄**：`\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運\vector_lib\vector_record.xlsx`
* **執行程式**：`delete_pkl.py`
* **程式內容**：讀取向量庫資料 -> 排除需刪除 `redis_key` -> 刪除 redis 與 pickle
* **執行方式 / 排程 / 負責人**：本地執行 / 不定時 / Hopper

### 3.4 查詢向量
* **讀取位置**：程式內調整
* **查詢欄位**：`user_input`、`emb_sentence`、`emb_sentence_lower` 或 `redis_key`
* **輸出位置**：`/docs/向量庫檢查`
* **執行程式**：`search_vec.py`
* **程式內容**：多工具多方法搜尋向量資料
* **執行方式 / 排程 / 負責人**：本地執行 / 不定時 / Hopper

---

## 4. 每周維運

### 4.1 每周複查週報產出及寄信
* **程式位置**：`TP-IOTFS-V02`, `D:\Scheduled_Task\aia_weekly_report`
* **寄信名單**：`D:\Scheduled_Task\aia_weekly_report\sendmail\mail_list_XX.txt`
* **執行程式**：`weekly_report.py`
* **程式內容**：整理前一周複查資料，統計並寄出信件。新增或下架寄信國家時，於 `sendmail` 資料夾中調整各 site 檔案。
* **執行位置**：`[SQL Server] -> SQL agent -> W1_1000_AIA_weekly_report`
* **排程時間 / 負責人**：每周一 10:00 / Hopper

### 4.2 計算每周例句成長
* **向量庫變化紀錄**：`\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運\vector_lib\vector_record.xlsx`
* **執行程式**：`search_vec.py` (`compare_pickle_versions()`)
* **程式內容**：
  * `vector_record.xlsx` 保存 brainhub 以及手動處理向量庫資料的紀錄 -> 檢查向量資料進出狀況。
  * `compare_pickle_versions` 會計算目前向量庫資料夾中的資料數量 -> 檢查 brainhub 處理是否正常。
* **執行方式 / 排程 / 負責人**：本地執行 / 不定時 / Hopper

---

## 5. 每月維運

### 5.1 每月更新 CSC (genio) 意圖例句
* **genio 向量庫**：`\\TP-TABLEAU-V05\DSTeam\Projects\202305_KB Chatbot\intent_vec\csc_intentVec_gpt4o_addIntent_ada003.pickle`
* **AIA 向量庫**：`\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運\vector_lib`
* **產出清單**：
  * 刪除清單：`/output/monthly_upload_genio_vec/delete_report_{timestamp}.xlsx`
  * 上傳清單：`/output/monthly_upload_genio_vec/upload_report_{timestamp}.xlsx`
* **執行程式**：`monthly_upload_genio_vec.py`
* **程式內容**：整理 genio 為 CSC 負責的意圖資料 -> 判斷 AIA 舊問句是否改答案 -> 新問句與改答案一起上傳向量庫。
* **執行方式 / 排程 / 負責人**：本地執行 / 每月底 / Hopper

### 5.2 每月高相似複查
* **AIA 向量庫**：`\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運\vector_lib`
* **高相似紀錄**：`output/monthly_check_similarity/review_highsim_monthly_{YYYYMMDD}.xlsx`
* **執行程式**：`monthly_check_similarity.py`
* **程式內容**：計算向量庫的高相似狀況，產出高相似紀錄檔案，提供 cross、mkt 給 GTM 複查。待完成複查後，再手動進行改向量庫答案。
* **執行方式 / 排程 / 負責人**：本地執行 / 每月底（**目前暫停**） / Hopper

### 5.3 每月筆數檢查
* **AIA 向量庫**：`\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運\vector_lib`
* **產出路徑**：`output/monthly_vector_library_check/`
  * Pickle 刪除清單：`delete_record_{version}_{YYYYMMDD_HHMMSS}.xlsx`
  * Redis 統計資料：`intent_q_count_{version}_{YYYYMMDD}.xlsx`
  * Redis 上傳紀錄：`redis_upload_record_{version}_{YYYYMMDD_HHMMSS}.xlsx`
  * Redis 刪除紀錄：`redis_delete_record_{version}_{YYYYMMDD_HHMMSS}.xlsx`
* **執行程式**：`monthly_vector_library_check.py`
* **程式內容**：
  1. **Pickle 檔案清理**：刪除所有完全重複問句 -> 重新上傳一筆問句。
  2. **Redis 資訊統計**：各 `redis_type` 數量。
  3. **根據 Pickle 清理 Redis 資料**：上傳 Redis 缺少資料、刪除 Redis 多餘資料。
* **執行方式 / 排程 / 負責人**：本地執行 / 每月底 / Hopper

---

## 6. Prompt 調整與型號替換

### 6.1 Prompt 命中率測試
* **檔案位置**：`AIA-意圖判斷`
  * 意圖對照表、定義：`Intent_List_Test.xlsx` (`sheet = 'ActionDesc_v3'`)，線上定義：`Description_V21` (需調整)
  * 測試資料：`csc_intent_test_result_20250409.xlsx` (`sheet = 'rawData'`) (固定)
  * 命中率紀錄：`intent_prompt_optimization_result.xlsx` (`sheet = 'overallResult'`) (紀錄)
  * 線上 Prompt：`aia_intent_detect_prompt_v21.2.txt` (需調整)
  * LLM model：`gpt-4.1-mini` (需調整)
  * 產出結果：`intentTesting_{system}{版本}_{model}.xlsx` (需調整)
* **執行程式**：`intentDetect-gpt-notebook.ipynb`
* **程式內容**：調整使用的 LLM 模型 -> 讀取意圖對照表、調整意圖定義 -> 讀取測試資料 -> 調整 prompt -> 紀錄命中率。（所有設定與路徑皆要手動確認調整）
* **執行方式 / 排程 / 負責人**：本地執行 / 不定時 / Hopper

### 6.2 LLM 意圖判斷 (`Intent_classifier.py`)
* **功能目的**：AIA 流程中，特定情境下會有 LLM 判斷意圖。
* **新增或下架意圖時**：需修改意圖判斷 prompt，測試計算命中率後，請 PM 開 Jira 單，請 AE 部署。
* **連動通知**：意圖判斷 prompt 有調整時，需通知 **Gina** 修改 `master_agent` `task_analysis` 的 prompt。

### 6.3 型號替換 (`model_replace.py`)
* **功能目的**：AIA 流程中，為優化意圖判斷能力，將 `user_input` 中的型號替換為 `asusspd`，減少型號干擾。
* **修改流程**：需修改型號替換 prompt，測試計算命中率後：
  * 通知 **AE** 修改 AIA 的 `GPT_reply` prompt。
  * 通知 **Gina** 修改 `master_agent` 的 `model_replace` prompt。

---

## 7. 常見作業與問題處理

### 7.1 向量庫調整
1. Jira 單或 Jasmine 提出需要調整向量庫資料（包含新增、修改、刪除）。
2. 取得例句以及意圖。
3. 確認該例句在向量庫的狀況：
   * 使用 `search_vec.py`
   * 使用「搜尋向量庫 API」確認例句相似度
4. 判斷處理方式：
   * 若 **意圖答案錯誤** 或 **意圖相似度 < 0.99** -> 加入向量庫。
   * 若 **意圖為 `only-chat`** -> 找 AE 確認原因以及處理方式。
   * 若 **向量庫意圖答案正確** -> 回覆提出者說明查看狀況，並確認處理方式。

### 7.2 新增意圖
1. PM 通知要上線新意圖，確認提供新意圖例句 -> 寫入向量庫。
2. `aia_intent_list.xlsx` 建立新意圖相關資料。
3. 提供新意圖資訊 (`redis_hide`, `redis_type`, `type2_mapping`, `intent_id`) 給 brainhub、AE、Redis search 負責人。
4. 計算新意圖例句與向量庫的相似度，提供高相似資料給 PM 複查 -> 改答案。
5. 確認新意圖例句皆低相似 -> 寫入向量庫，提供新意圖 **5-10 句** 給 PM 與 AE (愷謙) 測試。
6. 修改 LLM 意圖判斷 prompt，加入新意圖定義。
7. 提供新意圖資訊、新意圖 prompt 給 AE 部署 AIA、給 Gina 部署 `master_agent`。

### 7.3 下架意圖
1. PM 通知要下架意圖。
2. `aia_intent_list.xlsx` 資料修正 -> `status=0`、填寫下架時間。
3. 提供向量庫中該意圖的所有例句給 PM 改答案 -> 修改向量庫意圖答案。
4. 修改 LLM 意圖判斷 prompt，刪除該意圖定義。
5. 提供修改後意圖資訊、修改後意圖 prompt 給 AE 部署 AIA、給 Gina 部署 `master_agent`。

### 7.4 新國家上線
1. PM 通知新國家要上線（參考 Jira Sub-task：`[DataRD] Weekly report & Dashboard 新增國家`）。
2. 修改 weekly report 收件名單。
3. 確認隔週是否有成功寄出周報給新國家。

---

## 8. 後續代辦事項

1. 從 PM 收到調整向量庫資料的需求。
2. 向量庫資訊的統整。
3. 模型調整與命中率測試。

---

## 9. 相關文件與路徑清單

| 項目 / 檔名 | 說明 | 位置 |
| :--- | :--- | :--- |
| **AI Assistant_Info** | AIA 紀錄 | [SharePoint 連結](https://asus-my.sharepoint.com/:x:/r/personal/jasmine_sun_asus_com/Documents/Work/Project/SuperGenio/AI%20Assistant_Info.xlsx?d=w3a63231e9ffa44f4b12ab17adebbee0a&csf=1&web=1&e=qchodz) |
| **AI Assistant 專案 Shared folder** | 向量庫位置 | `\\TP-TABLEAU-V05\DSTeam\Projects\2023Q4_ai_assistant\向量庫維運\vector_lib\` |
| **Intent 對照表** | - | `/aia_intent_mapping.xlsx` |
| **5.0 向量庫** | - | `./large3/aia_v5_wKey_4ogoogle_large3.pickle` |
| **5.1 向量庫** | - | `./large3/aia_v51_wKey_4ogoogle_speci_large3.pickle` |
| **6.0 向量庫** | - | `./large3/aia_v6_wKey_4ogoogle_replace_large3.pickle` |
| **Weekly report 收件名單** | 收件名單表 | [Google Sheets 連結](https://docs.google.com/spreadsheets/d/1_onZq2EWzy7J9IbpZDaOtnpnVOLLh6IhJaPqZPShYWs/edit?gid=0#gid=0) |
| **[AI Assistant] Flowchart_IntentDetection** | DataTeam 部內作業紀錄 / 意圖判斷流程 | [Miro 連結](https://miro.com/welcomeonboard/UGhFV2FSdG5HTlYyYmU1RmQ0RllUekNPVWpERUdNWkxhZkd5cDJJclZ2czRWRjVBc1FsRkJXMTRJM3FDT0ZvN3hjRGZCM0VSSTVicnR1MTR4ZXpSeUYzRFBTYWY5S2VwZjRwTHJlYzJ0eVc1dTFlVHU1ejRlQVBsVmtEeTNGMVByVmtkMG5hNDA3dVlncnBvRVB2ZXBnPT0hdjE=?share_link_id=151389901953) |