# Unit 04 · v0.4.0 RAG & MCP Foundation

這個版本示範「查出有權讀的營收與現行 SOP，附上可核對的證據」。使用者明確選擇工具組合。查詢由固定程式組裝，文件內容不參與工具選擇。既有非同步 LangGraph 路徑保留原來的營收與期間比較功能。

## 架構

```mermaid
flowchart TB
    U[已登入使用者] --> A[FastAPI]
    A -->|runs| R[(runtime)]
    W[Agent Worker] --> R
    W --> S[Analytics Service]
    A -->|consult| C[MCP Client]
    C -->|Streamable HTTP| M[MCP Server]
    M --> I[Identity Repository]
    M --> S
    S --> B[(business RLS)]
    M --> H[Hybrid Retrieval]
    H --> K[(knowledge RLS)]
    O[受信任的匯入 CLI] --> J[(PostgreSQL Jobs)]
    J --> P[Ingestion Worker]
    P --> K
```

## 重現一筆跨工具查詢

先依 [README](../README.md) 初始化並登入。以下 ID 1 是全新 seed 的台北店，其他環境請向 /stores 確認。Worker CLI 只有受信任的維運人員能操作。

```bash
docker compose exec ingestion python -m app.modules.knowledge.ingestion submit 1 SOP-001 scripts/demo_sop.md
```

記下回傳的 (doc, rev)。等候 Worker 發布。在 Swagger 已授權狀態呼叫 **POST /api/v1/agent/consult**。

```json
{
  "mode": "both",
  "store_id": 1,
  "start": "2026-11-01",
  "end": "2026-12-01",
  "query": "缺貨"
}
```

- sales 需要日期，採 Asia/Taipei 左閉右開區間，1–366 天。sop 需要 1–200 字查詢。both 同時需要兩者。未知欄位回 422。
- 預期 completed，evidence.sales.sales.net_sales 為 440.00 TWD。evidence.sop.passages 含「盤點缺貨商品，通知店長補貨。」以及 store_id、doc、source、rev、seq、score。as_of 為本次工具產生結果的時間。
- 以相同 source 送入新文字即可更新。不同文件可用 docker compose cp 將 UTF-8 純文字或 Markdown 複製至 ingestion 的 /tmp，再把 CLI 最後一個參數改成該路徑。沒有 PDF/OCR 或自動同步來源。
- 以實際 doc 替換下方 1。撤銷立即隱藏該文件所有版本，本版不提供復權指令。若無其他命中，同一請求變成 partial，SOP 為 no_data，營收保留。

```bash
docker compose exec ingestion python -m app.modules.knowledge.ingestion revoke 1
```

| 回應 | 呼叫方處理 |
|---|---|
| 401 / 403 | 檢查登入、角色與門市。拒絕整次請求，不顯示任何部分資料 |
| 200 completed | 所選工具皆有證據 |
| 200 partial | 只展示成功部分，其他工具各自有狀態 |
| 200 insufficient_data | 無命中或無交易，不能當成營收 0 |
| 200 unavailable | 沒有成功證據且有基礎設施或工具錯誤，檢查 timeout / unavailable |

## 循序與授權

```mermaid
sequenceDiagram
    participant U as 使用者
    participant A as Agent API
    participant M as MCP
    participant D as PostgreSQL
    U->>A: JWT + store + mode
    A->>D: 查即時身分與門市
    alt 權限不足
        A-->>U: 403
    else 通過
        par sales
            A->>M: initialize + get_sales
            M->>D: 重驗身分及 SQL 彙總
            M-->>A: TWD 與期間
        and sop
            A->>M: initialize + search_sop
            M->>D: 重驗身分及現行版本 RLS
            M-->>A: 片段及引用
        end
        A->>D: 複核權限、版本、原文
        A-->>U: 狀態與結構化證據
    end
```

MCP SDK 1.29.0 使用內網 http://mcp:8000/mcp。每次工具獨立 session，API 以獨立密鑰簽發 30 秒委派 JWT，限定 issuer、audience、subject、門市與工具。MCP 不取得 API 簽章密鑰、寫入或 migration 密碼。工具無 user_id 輸入。測試涵蓋 initialize、tools/list、tools/call、錯誤及拒絕。HTTP 200 仍要檢查 isError 與 structuredContent.status。每工具 4 秒外層逾時，HTTP I/O 3 秒，沒有自動重試；取消客戶端等待不保證 DB 已停止。

限單一企業，SOP 共用 sales:read 與門市授權。RLS 的交易內設定由可信查詢程式提供，持有 DB 帳密者能設定 scope，所以不可對外提供任意 SQL。沒有企業級 OAuth 授權伺服器、mTLS、獨立部門 ACL 或多租戶隔離。文件只以資料欄位回傳，前端須以純文字呈現。consult 不保存原文或對話記憶，每次重新檢索。舊 runs 仍由原流程重驗門市。已送到用戶端的資料無法追溯收回。

## 資料模型與故障處理

```mermaid
erDiagram
    STORES ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ VERSIONS : retains
    VERSIONS ||--|| INGESTION_JOBS : schedules
    VERSIONS ||--o{ CHUNKS : publishes
    DOCUMENTS {
      bigint id PK
      bigint store_id FK
      text source
      int latest
      int active
      boolean enabled
    }
    VERSIONS {
      bigint doc PK
      int rev PK
      text digest
      timestamptz created
      timestamptz published
    }
    CHUNKS {
      bigint doc PK
      int rev PK
      int seq PK
      vector embedding
      tsvector terms
    }
```

1. 同門市與來源以列鎖序列化，內容 SHA-256 與最新版本相同就回傳既有 ID。變更時只重新處理該份文件。latest 表示已收到，active 表示已發布。等待更新時舊版仍可查，敏感撤件務必先 revoke。
2. Worker 用 FOR UPDATE SKIP LOCKED，單筆交易寫入片段並更換指標。失敗回滾 savepoint，程序崩潰由 DB 回滾整筆工作。過時或已撤銷工作標記 obsolete。非空段落每段 480 字、重疊 60 字，每文件最多 100000 字、512 段。
3. 失敗最多 3 次，指數退避加隨機延遲，dead 為資料庫內的死信佇列。先排除失敗原因，再用下列指令重送最新 dead 版本。無效文件可直接提交修正版。
4. 檢索先過濾門市與 active 版本。中文雙字、英數詞進 PostgreSQL 全文搜尋，另一支用 128 維離線雜湊向量計算 cosine distance。各取前 30 名以 RRF 加總 1/(60+排名)，最後須有詞彙證據，最多 5 段。這項保守限制避免雜湊碰撞造成假答案，會漏掉純同義改寫。GIN/HNSW 已建立，目前精確排名會掃描授權集合，未宣稱 ANN 加速。

```bash
docker compose exec ingestion python -m app.modules.knowledge.ingestion retry 1
docker compose logs --tail=60 ingestion mcp backend
docker compose exec backend python -c "import urllib.request as u; print(u.urlopen('http://mcp:8000/ready',timeout=4).read())"
```

內網抓取 ingestion:9101/metrics 和 mcp:8000/metrics/。監控 bizops_ingestion_jobs_total、bizops_publish_seconds、bizops_mcp_calls_total 與 bizops_retrieval_seconds。以有權限的維運連線檢查積壓，禁止將 body、Token、全文或密碼寫入告警。

```sql
SELECT status, count(*), max(now()-v.created) AS oldest
FROM knowledge.ingestion_jobs j JOIN knowledge.versions v USING(doc,rev)
WHERE status IN ('queued','dead') GROUP BY status;
```

若最老待處理時間超過 10 分鐘，先檢查 Worker、死信、連線池與鎖。前台延遲同步升高時暫停回填，確認前台恢復再恢復消費。Worker 採獨立單連線池。回滾時先停新寫入和查詢入口，保留資料表與已撤銷旗標，回到舊 API 及 Agent Worker。降版會刪除知識表，僅在可拋棄環境執行。備份恢復後須先核對最新撤權紀錄。
