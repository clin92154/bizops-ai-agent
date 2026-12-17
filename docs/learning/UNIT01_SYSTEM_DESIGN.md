# Unit 01 — System Design 學習講義

日期：2026-12-15。以 BizOps AI 為案例；內容為已完成理論課程的整理，非實作證明。

## Part A — Fundamentals

| 名詞 | 概念 | BizOps AI |
|---|---|---|
| FR | 系統要做什麼 | 查營收、檢索 SOP |
| NFR | 品質與限制，盡可能量化 | SQL 結果正確率目標、權限測試 |
| HLD | 系統元件及關係 | Web、Backend、DB、MCP |
| LLD | 模組內部實作 | SQL 驗證器介面 |
| Separation of Concerns | 職責分離 | Backend 負責安全與商業邏輯，不只是轉送 |

前端不得持有資料庫憑證或 LLM API Key；後端驗證身分、權限及輸入。LLM 生成 SQL 草案，程式驗證、執行並計算正確數值。SQL 結果與證據才是數值來源。

## Part B — Architecture views

C4：Context（系統邊界及外部關係）、Container（應用程式/資料儲存）、Component（容器內模組）、Code（程式碼細節）。Deployment 是實際部署環境；Sequence 是互動順序；ERD 是資料關係。C4 Container 不等於 Docker Container。參考 [正式圖](../architecture/README.md)。Nginx 作反向代理與靜態前端服務；公開必要 HTTPS 入口，不公開 DB/MCP。最小權限與網路隔離是不同控制層。

## Part C — Software architecture

| 模式 | 部署 | 取捨 |
|---|---|---|
| Monolith | 單一應用 | 簡單，模組品質依設計 |
| Modular Monolith | 同一應用內明確模組 | 低維運複雜度；模組共享部署與資源 |
| Microservices | 可獨立部署服務 | 可獨立擴容，但網路與資料一致性更複雜 |

SRP：單一變更理由。Low Coupling：減少不必要依賴。High Cohesion：相關職責集中。Adapter：集中外部供應商介面差異，換模型仍需評估。Vertical scaling 增加單機資源；horizontal scaling 增加同版本執行個體，不複製原始碼。Stateless backend 不依賴本機 session，外部共享狀態需授權及併發控制。先觀測、定位、優化、隔離、驗證，再決定拆出 worker。

## Part D — AI agent architecture

| 技術 | 職責 |
|---|---|
| LLM API | 語言理解、推理、生成 |
| Function calling | 模型提出結構化工具請求；後端執行 |
| LangChain | 模型、工具、檢索與高階 Agent 整合 |
| LangGraph | State、Node、Edge、條件分支、持久化 |
| Text-to-SQL | 精確結構化查詢，需獨立權限與驗證 |
| RAG | 檢索相關外部知識；向量只是其中一種方式 |
| MCP | Host/client/server 標準介接；不取代 REST 或 function calling |
| Context | 此次模型所見資訊 |
| Memory | 保存及取回短期或長期資訊 |
| State | 目前任務的資料 |
| Checkpoint | 保存圖狀態，非整個系統備份 |

受控 Agent：程式限制路徑、安全、重試、成本，模型選擇允許的工具。Timeout 可在安全及預算條件下退避重試，加入 jitter；耗盡預算降級。歷史快取須標註時間及驗權。熔斷器可後續導入（Closed/Open/Half-open）。冪等性避免重試/恢復產生重複效果。

案例：營收 125 萬降至 106 萬，減少 19 萬（15.2%）；缺貨 8 天 × 歷史日均 20 件 × 500 元 = 潛在損失 8 萬，約為下降額 42.1%。這不是因果貢獻率，需考慮替代、需求、季節性、促銷及比較區間。區分 Fact、Estimation、Hypothesis、Recommendation。數值由 SQL/Python 計算並溯源，不能僅靠結構化輸出。

## Part E — ADR and interview

ADR 記錄背景、替代方案、決策、優缺點及重新評估條件；見 [八項 ADR](../adr/README.md)。需求先於技術選型。容量規劃：請求速率 × 每任務模型呼叫數 = LLM RPM；再乘每次平均 token = TPM 估算。檢查 DB connection pool、CPU、I/O、配額、P95、成本及門市隔離。SLI 是測量指標、SLO 是目標、SLA 是承諾協議。Compose 不是高可用方案，Kubernetes 也不自動保證 HA。

## 待補強

P0：SQL AST、RLS/RBAC/JWT、索引/交易、Agent Evaluation、Evidence Validation。P1：Checkpoint/冪等、容量規劃/連線池、SLI/SLO/SLA。P2：完整熔斷器。Unit 02 先處理資料模型和安全邊界。
