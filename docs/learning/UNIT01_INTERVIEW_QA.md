# Unit 01 — Interview Q&A

以自己的話回答並舉實例。以下是設計階段參考答案；尚未完成的功能不可寫成已達成的履歷成果。

| 題目 | 參考回答重點 |
|---|---|
| FR 與 NFR 差異？ | FR 定義功能，NFR 定義品質和限制；如營收查詢及其正確率、資料隔離驗收。 |
| 為何前端不連 DB 或持有 API Key？ | 瀏覽器內容可被檢視；後端控制憑證、身分、權限和資源使用。 |
| 為何不直接執行 LLM SQL？ | 模型可能生成不合法或越權查詢。唯讀角色、AST、allowlist、RLS、timeout、參數化及結果限制共同防護。 |
| HLD / LLD？ | 前者描述整體架構與關係；後者描述內部介面與實作。 |
| C4 四層？ | Context、Container、Component、Code；由外往內。 |
| C4 Container 與 Docker？ | 前者是邏輯應用/儲存單元，後者是執行隔離環境；部署圖另描述 VM/replica。 |
| Nginx 與 5432？ | 靜態檔案和反向代理；只公開必要入口，DB 內部使用並獨立驗權。 |
| 為何 Modular Monolith？ | 小團隊與 MVP 降低分散式系統負擔，模組邊界維持測試與演進能力；共享部署與資源是代價。 |
| 低耦合、高內聚？ | LLM adapter 降低供應商耦合；SQL 生成、驗證及執行集中在 SQL 模組。 |
| 如何水平擴容？ | 同版本多 replicas、負載平衡、外部共享狀態、權限與併發控制。DB/LLM quota 仍可能是瓶頸。 |
| RAG 匯入拖慢 API？ | 觀測定位、批次/資源優化、必要時獨立 worker，再量化驗證。 |
| Workflow vs Agent？ | 預定路徑 vs 根據任務與結果動態決策；BizOps 用受控工作流限制模型自主性。 |
| Function Calling vs MCP？ | 模型輸出工具請求 vs 標準化外部介接協定；後端執行工具，MCP server 可使用 REST。 |
| LangChain vs LangGraph？ | 應用整合和高階抽象 vs 有狀態流程編排；LangChain 不限線性。 |
| SQL vs RAG？ | 精確數值統計用 SQL；政策和報告語意檢索用 RAG。 |
| Context/Memory/State/Checkpoint？ | 當次輸入、保存取回資訊、當前任務資料、流程保存點。 |
| MCP timeout？ | 安全且有限的退避重試、總 deadline、結構化錯誤；標註快取時效或部分回答，不捏造。 |
| 如何證明營收下滑因缺貨？ | 先驗權及對齊期間，查 SQL/MCP/RAG，程式計算，區分已知事實與反事實估算；不可將相關性當因果。 |
| 為何 pgvector？ | 既有 PostgreSQL 整合、維運簡單；代價為資源競爭，依基準測試評估拆分。 |
| 為何 Compose 而非 K8s？ | MVP 易重現、成本低；多節點/獨立擴容等需求才評估 K8s，HA 另設計。 |
| 100 家門市如何規劃？ | 角色/門市權限、資料量及時效、峰值 RPM/TPM、DB 連線和查詢、延遲與成本、失敗預算。 |
| 如何防止虛假數值？ | 可信工具和確定性計算、evidence ID、日期/單位、數值驗證；無法驗證時拒答/部分回答。 |

## 兩分鐘專案介紹（設計階段）

BizOps AI 設計目標是讓零售營運人員以自然語言查詢銷售、庫存及政策資料。例如分析營收下降是否與缺貨相關。規劃 React/FastAPI 前後端架構，後端採 Modular Monolith，使用 LangGraph 受控編排 SQL、RAG 與 MCP 工具。重點是資料隔離、SQL 驗證、證據溯源、有限重試和測試評估，而非單純生成回答。初版規劃 PostgreSQL + pgvector、Docker Compose，降低運維成本；後續以實測決定擴容及拆分。實作完成後才加入實際測試結果。
