# Unit 02 學習成果與實作導覽

| Part | 核心觀念 | 對應交付 |
|---|---|---|
| A | PK/FK、1NF/2NF/3NF、ERD、資料粒度 | DATABASE_DESIGN、business/identity ERD |
| B | JOIN、CTE、Window、Index、EXPLAIN、ACID、Deadlock、Pool | sales CTE、索引、golden fixture |
| C | HTTP、REST、ASGI、Pydantic、DI、Async/Await、SSE | API_DESIGN、OpenAPI、routes |
| D | JWT、Argon2id、RBAC、ABAC、RLS、Secret | SECURITY_DESIGN、角色/政策/測試 |
| E | Django→FastAPI、ORM、Repository、Unit of Work、Migration | BACKEND_DESIGN、module structure、Alembic |
| F | pytest、Fake/Stub/Mock、Docker、Health、CI | TEST_PLAN/REPORT、compose、CI |

## 面試複習與實作練習

1. **JOIN Fan-out**：3 筆商品、2 筆退款直接 JOIN 得 6 列；分別聚合到相同 grain 再整合。觀察 `SALES_SQL`，修改本機 SQLite 測試的資料並驗算，之後在 PostgreSQL 重做。
2. **Index / EXPLAIN**：先確認 slow query 與 I/O、Lock、Pool，再用 execution plan。增加合適索引，不為每一欄建立索引；用 synthetic data 測量，而非宣稱加速。
3. **Connection Pool**：每 worker 兩個 pool，每 pool 最大 5，總容量 10 × replicas × workers，加上維運連線。觀察 pool wait/active connections。Session 不是 global cache。
4. **AuthN / AuthZ / RLS**：驗 JWT 後查 DB 取得真實權限；Service 檢查 requested store；DB role 和 RLS 防止固定 SQL 漏過濾。自訂 GUC 不是任意 SQL 安全邊界。
5. **Repository / DI / UoW**：Router 處理 HTTP、Service 決定商業規則、Repository 存取資料；透過 Fake 注入驗證服務。多項寫入在相同交易中原子提交。
6. **Mock / Stub / Fake**：Stub 回固定答案、Fake 有簡化實作、Mock 驗證互動。`tests/unit/conftest.py` 用 Fake repository，不等於真實 PostgreSQL 測試。
7. **Liveness / Readiness**：存活只驗程序；就緒檢查必要依賴，故障時 503。Startup probe 供 Kubernetes 慢啟動使用，本階段未部署 K8s。外部 LLM 故障不應讓 liveness 重啟所有 Pod。
8. **Troubleshooting**：`docker compose ps -a` → logs → DNS (`socket.gethostbyname('db')`) → TCP (`socket.create_connection(('db',5432),3)`) → pg_isready → app SQL；辨別憑證、Schema、Lock 或 Pool 問題。
9. **CI/GO-NO-GO**：unit+integration、lint、image build、secret/vulnerability scanning、review、必要狀態檢查；實際上線還需 UAT、backup/restore、負載與監控。Coverage 非充分條件。

先通過 PostgreSQL 與 Compose gate，再進 Unit 03。講義與測驗原成績另存於學習資料，不將未跑過的測試當作履歷成果。
