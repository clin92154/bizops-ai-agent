# Learning tracker

Learning scores reflect theory and written quizzes only, not certification or implementation completion. Implementation acceptance is tracked separately. Unit 01 architecture baseline preserved.

| Unit 01 part | Score |
|---|---:|
| A Fundamentals | 88 |
| B C4 | 91 |
| C Patterns | 85 |
| D Agent architecture | 88 |
| E ADR | 88 |
| Mean | 88 |

| Unit 02 part | Original | Final assessment | Status |
|---|---:|---:|---|
| A Database design | 86 | 86 | Pass |
| B SQL optimization | 70 | 90 (4-question reassessment) | Pass |
| C REST/FastAPI | 91 | 91 | Pass |
| D Security | 91 | 91 | Pass |
| E Architecture (Django bridge) | 78 | 96 (4-question reassessment) | Pass |
| F Testing/Docker | 92 | 92 | Pass |
| Mean of final assessments (rounded) | | 91 | 6/6 |

| Unit | Learning | Implementation |
|---|---|---|
| 01 System Design | Complete | Design baseline |
| 02 Backend and Database | Complete | Foundation GO; [CI #1](https://github.com/clin92154/bizops-ai-agent/actions/runs/49989653656): 53 tests passed (45 unit/API, 8 real PG), 90% unit/API coverage |
| 03 AI Agent | A–F complete | v0.3 Foundation GO; [CI PASS](https://github.com/clin92154/bizops-ai-agent/actions/runs/50725393102): 102 distinct tests passed, 75% unit/API/eval statement coverage |
| 04 RAG and MCP | Not started | Reserved schemas only |
| 05 Production Engineering | Not started | No production deployment |

Theory completion: 3/5 units (60%, equally weighted). Unit 03 Part A–F completed; practical acceptance tracked separately. M02 closed 2026-12-17. M03 implementation, local acceptance and remote Compose CI completed 2026-12-21; see [Test Report](../TEST_REPORT.md). Production NO-GO; ready to begin Unit 04 RAG & MCP.

## Unit 04 · RAG & MCP Engineering

A–H theory and Foundation implementation covered. [Walkthrough](../RAG_MCP.md) · [Evidence](../TEST_REPORT.md)

- A–C：說明向量與文字檢索、分段、重複投遞和版本切換。
- D–E：用固定樣本解釋排名品質、拒答與權限撤銷。
- F–G：用 SDK 驗證交握、工具契約、身分委派與跨容器連線。
- H：以 Worker 停止、權限撤銷和時限測試說明降級。待做正式負載、付費模型成本與災難復原演練。
