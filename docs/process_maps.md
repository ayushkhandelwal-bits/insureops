# Process Maps, Data Flow and Architecture

Diagrams are in Mermaid (render on GitHub, in VS Code with a Mermaid extension, or at mermaid.live).

## 1. AS-IS health claim process (typical, based on IRDAI circulars and industry practice)

Pain points are marked ⚠. The process steps are generic; the pain points are what the synthetic analysis quantifies.

```mermaid
flowchart LR
    A[Claim intimation] --> B{Cashless?}
    B -- Yes --> C[Pre-authorisation request<br/>from hospital]
    C --> D[TPA / insurer review<br/>SLA 1 h]
    D --> E[Treatment]
    E --> F[Discharge authorisation<br/>SLA 3 h]
    B -- No --> G[Customer pays hospital]
    G --> H[Reimbursement documents<br/>submitted]
    F --> I[Document verification]
    H --> I
    I --> J{Complete?}
    J -- No --> K[Query raised to hospital<br/>or customer ⚠ rework, days of waiting]
    K --> I
    J -- Yes --> L[Medical review / bill audit]
    L --> M{Decision}
    M -- Approve --> N[Settlement payment]
    M -- Repudiate --> O[Repudiation letter]
    P[Staffing set on last quarter's volume ⚠<br/>queues build in monsoon peak] -.-> I
    Q[No stage-level visibility of TPA work ⚠] -.-> D
```

## 2. TO-BE process with decision support

```mermaid
flowchart LR
    A[Claim intimation] --> B{Cashless?}
    B -- Yes --> C[Pre-authorisation] --> D[Review, SLA 1 h<br/>✓ hourly SLA monitor]
    D --> E[Treatment] --> F[Discharge authorisation, SLA 3 h]
    B -- No --> H[Documents submitted]
    F --> X[✓ Completeness check at intake<br/>checklist by claim type]
    H --> X
    X --> I[Document verification]
    I --> J{Complete?}
    J -- No --> K[Single consolidated query<br/>✓ tracked by reason]
    K --> I
    J -- Yes --> L[Medical review] --> M{Decision} --> N[Settlement]
    M --> O[Repudiation]
    FC[✓ 6-month inflow forecast] --> SP[✓ Monthly staff plan<br/>backlog ≤ 2 days] -.-> I
    AG[✓ Weekly aged-claim review<br/>by count and amount] -.-> M
    TP[✓ TPA stage timestamps<br/>in SLA contract] -.-> D
```

## 3. Data flow

```mermaid
flowchart TB
    R1[IRDAI Handbook 2024-25<br/>Tables 53, 62, 66, 72<br/>REAL] --> ING[data_ingestion.py<br/>parse as published]
    R2[IRDAI Handbook 2023-24<br/>FY 2014-15 only] --> ING
    ING --> DQ[data_quality.py<br/>checks + report]
    ING --> PROC[(data/processed<br/>tidy CSVs)]
    PROC -- calibration ratios only --> SYN[synthetic_generator.py<br/>Insurer X, queue simulation]
    SYN --> SCSV[(data/synthetic<br/>SYNTHETIC)]
    PROC --> DB[(SQLite insureops.db<br/>irdai_* tables)]
    SCSV --> DB2[(SQLite insureops.db<br/>syn_* tables)]
    DB2 --> VAL[validate_synthetic.py]
    DB2 --> FC[forecasting.py<br/>MODEL]
    DB --> FC
    FC --> CAP[capacity_planning.py<br/>SIMULATED]
    FC --> OUT[(model_* tables)]
    CAP --> OUT
    DB --> APP[Streamlit app]
    DB2 --> APP
    OUT --> APP
```

Real and synthetic data share a database file but are never joined: synthetic generation uses only aggregate real ratios as calibration targets.

## 4. Application architecture

```mermaid
flowchart LR
    U[User browser] --> ST[Streamlit app.py<br/>7 pages]
    ST --> UI[ui.py<br/>styling, badges, charts]
    ST --> AN[analytics.py]
    ST --> CP[capacity_planning.py]
    ST --> AI[ai_assistant.py]
    AN --> RO[(SQLite<br/>read-only connection)]
    CP --> RO
    AI --> V[sql_validator.py<br/>allow-list, authorizer,<br/>LIMIT, timeout]
    V --> RO
    AI -. optional, key from env .-> G[Gemini API<br/>free tier]
```

## 5. AI assistant flow

```mermaid
flowchart TB
    Q[Question] --> S{Out of scope?<br/>reasons, fraud, diagnosis,<br/>monthly IRDAI, other lines}
    S -- Yes --> NO[The current dataset does not contain<br/>sufficient information to answer this question.]
    S -- No --> W{What-if scenario?}
    W -- Yes --> SIM[Run capacity model<br/>SIMULATED]
    W -- No --> GEN{Gemini key?}
    GEN -- Yes --> LLM[Gemini: schema + rules → JSON with SQL<br/>or 'unanswerable']
    GEN -- No --> RULES[Rule set: approved SQL<br/>for common questions]
    LLM --> CHK[Validate SQL]
    RULES --> CHK
    CHK -- Fail --> NO
    CHK -- Pass --> RUN[Run read-only, LIMIT 1000, 5 s]
    RUN --> TXT[Answer text]
    TXT --> GR{All numbers in result?}
    GR -- No --> SUM[Deterministic table summary]
    GR -- Yes --> OUT[Answer + SQL + table + chart + origin badges]
    SUM --> OUT
```
