# Architecture views — BizOps AI v1.0 candidate

Status: Proposed. These are logical design views, not deployed topology or measured behavior. Each fenced Mermaid block mirrors the adjacent `.mmd` source for GitHub rendering. Update both together.

## Context

C4-style Level 1: users and external dependencies. [Editable source](context.mmd).

```mermaid
flowchart TB
    M[Store manager / analyst] -->|Ask questions and review evidence| B[BizOps AI]
    A[System administrator] -->|Manage users and access| B
    B -->|Read inventory and POS data| E[Mock ERP / POS]
    B -->|Inference and embeddings| L[LLM provider]
    K[Approved synthetic policy documents] -->|Import documents| B
    classDef external fill:#e5e7eb,stroke:#64748b,color:#111827
    classDef system fill:#1168bd,stroke:#08427b,color:#fff
    class E,L,K external
    class B system
```

## Container

C4-style Level 2: application/data boundaries and protocols. [Editable source](container.mmd).

```mermaid
flowchart TB
    U[Business user] -->|HTTPS| W
    subgraph S[BizOps AI system boundary]
      W[Web application - React and TypeScript] -->|HTTPS REST or SSE| B[Backend - FastAPI and LangGraph]
      B -->|SQL scoped roles| D[(PostgreSQL and pgvector)]
      B -->|MCP over HTTP| M[MCP business tool server - Python]
    end
    B -->|HTTPS inference and embeddings| L[LLM provider]
    M -->|REST read-only| E[Mock ERP / POS]
    classDef inside fill:#438dd5,stroke:#1168bd,color:#fff
    class W,B,D,M inside
```

## Component

C4-style Level 3: backend modules; no independent deployment implied. [Editable source](component.mmd).

```mermaid
flowchart TB
    W[Web application] --> API
    subgraph B[FastAPI backend boundary]
      API[API router and validation] --> AUTH[Authentication and authorization]
      AUTH --> G[LangGraph orchestrator]
      G --> SQL[SQL service]
      G --> RAG[RAG service]
      G --> MCP[MCP client service]
      SQL --> SG[SQL guard and executor]
      RAG --> ACL[Document access filter]
      MCP --> TP[Tool policy]
      G --> EV[Evidence and response validator]
      G --> ST[State and checkpoint repository]
      G --> LL[LLM adapter]
      SQL --> LL
      RAG --> LL
      G -.-> O[Telemetry and audit]
    end
    SG -->|Read only / RLS| DB[(PostgreSQL and pgvector)]
    ACL -->|Scoped retrieval| DB
    ST -->|Runtime role| DB
    O -->|Redacted audit metadata| DB
    TP --> MS[MCP server]
    LL --> LP[LLM provider]
```

## Deployment

Optional single-VM demo; 443 public only; internal services private. Mock ERP/POS is logically external but locally simulated as a container. [Editable source](deployment.mmd).

```mermaid
flowchart TB
    U[User browser] -->|HTTPS 443| N
    subgraph V[Cloud VPC - optional single Linux VM]
      subgraph D[Docker Compose network]
        N[Nginx - serves React and proxies API] -->|8000 internal| B[FastAPI container]
        B -->|5432 internal| P[(PostgreSQL / pgvector container)]
        B -->|8001 internal| M[MCP server container]
        P --- VOLUME[(Persistent volume)]
        M -->|Internal REST| E[Mock ERP / POS container]
      end
    end
    B -->|HTTPS outbound| L[LLM provider]
    CI[GitHub Actions - test and build] -.->|Approved deployment only| N
    VOLUME -.-> BACKUP[(Separate backup location)]
```

## Agent Sequence

Example multi-source analysis; tool selection conditional and retry bounded. Embedding and checkpoint details abbreviated. [Editable source](agent_sequence.mmd).

```mermaid
sequenceDiagram
    actor U as Store manager
    participant W as React
    participant B as FastAPI / LangGraph
    participant L as LLM provider
    participant D as PostgreSQL
    participant M as MCP server
    participant E as Mock ERP/POS
    U->>W: Why did revenue fall?
    W->>B: Analysis request + access token
    B->>B: Authenticate and derive store scope
    B->>L: Minimized context and tool schemas
    L-->>B: Typed intent and tool plan
    B->>B: Validate plan and SQL
    B->>D: Scoped read-only analytics query
    D-->>B: Sales metrics and provenance
    opt Inventory evidence required
        B->>M: Authorized inventory tool request
        M->>E: Scoped read-only query
        alt Successful
            E-->>M: Inventory + as-of timestamp
            M-->>B: Structured evidence
        else Timeout or failure
            M-->>B: Structured error
            B->>B: Bounded safe retry or mark unavailable
        end
    end
    opt Policy evidence required
        B->>D: Authorized vector retrieval
        D-->>B: Document snippets and versions
    end
    B->>B: Compute metrics and validate evidence
    B->>L: Evidence and structured response schema
    L-->>B: Draft narrative
    B->>B: Validate numbers, citations and limitations
    B->>D: Persist run and checkpoint metadata
    B-->>W: Validated success / partial / error response
    W-->>U: Facts, estimates, hypotheses, recommendations
```
