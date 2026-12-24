# ADR 0014 · Store-scoped SOP and read-only MCP

Accepted for v0.4.0 Foundation.

既有 PostgreSQL 16 已管理門市與交易。選擇 pgvector、全文檢索及 PostgreSQL 工作佇列，讓版本切換與工作完成可在同一交易提交。獨立 ingestion 角色與連線池降低前台受影響程度。代價是共用 I/O、歷史版本累積及精確排序成本，擴容前要測量延遲與召回率。

MCP 獨立程序只有讀權。以顯式 mode 取代模型自由規劃，新增同步 consult，避免把可能撤銷的原文複製到 v0.3 checkpoint。代價為每次交握與權限複核，無跨次 SOP 記憶。若要接遠端 embedding，先改成有租約的領取、交易外推論、提交時再次比對版本。新模型需獨立索引與重建，不能與舊向量混查。

[架構、操作與限制](../RAG_MCP.md)
