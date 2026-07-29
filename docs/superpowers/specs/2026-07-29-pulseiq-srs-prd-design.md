# Software Requirements Specification & Product Requirements Document

## PulseIQ — AI-Powered Hospital Decision Intelligence Platform

**Document Version:** 1.2
**Date:** 2026-07-29
**Status:** Draft for Review
**Document Standard:** IEEE 830-1998 (adapted) with integrated PRD elements

---

## Table of Contents

1. [Introduction & Business Context](#1-introduction--business-context)
2. [System Architecture & Technical Overview](#2-system-architecture--technical-overview)
3. [Functional Requirements](#3-functional-requirements)
4. [Non-Functional Requirements](#4-non-functional-requirements)
5. [Data Model](#5-data-model)
6. [API Specification](#6-api-specification)
7. [ML/AI Pipeline Specifications](#7-mlai-pipeline-specifications)
8. [Testing Strategy & Acceptance Criteria](#8-testing-strategy--acceptance-criteria)
9. [Project Phases & Milestones](#9-project-phases--milestones)
10. [Appendix](#10-appendix)

**Module 9 (Power BI Reporting & Embedded Analytics)** is specified within [Section 3](#3-functional-requirements), with cross-cutting updates in Sections 2, 4, 5, and 10.

---

## 1. Introduction & Business Context

### 1.1 Purpose

PulseIQ is an AI-powered hospital decision intelligence platform that transforms reactive hospital operations into proactive, data-driven decision-making. Rather than presenting historical dashboards, PulseIQ answers forward-looking operational questions — what tomorrow's patient volume will look like, whether ICU capacity will hold, which departments are trending toward overload, how many nurses are needed for the next shift, which patients are likely to have extended stays, and what the projected impact of a given operational change would be.

This document specifies the requirements for the system to be built, serving as the authoritative reference for engineering, data science, product, security, and compliance stakeholders throughout the design, build, and validation lifecycle.

**Target audience for this document:**
- Engineering teams (backend, frontend, ML/AI, DevOps)
- Product and clinical operations stakeholders
- Security and compliance reviewers
- QA and validation teams

### 1.2 Scope

PulseIQ consists of nine integrated modules:

1. **Hospital Operations Dashboard** — real-time KPIs and visual analytics
2. **Patient Flow Analytics** — journey tracking, bottleneck detection, cohort analysis
3. **Predictive Analytics** — admission forecasting, occupancy prediction, LOS prediction, risk classification
4. **Resource Optimization** — staffing, bed allocation, and OR scheduling optimization
5. **AI Decision Assistant** — conversational operations analyst grounded in hospital data and policy (RAG)
6. **Scenario Simulator** — discrete-event "what-if" simulation engine
7. **Explainable AI** — SHAP-based transparency layer for every prediction
8. **Digital Twin** — virtual hospital replica for spatial visualization and safe simulation
9. **Power BI Reporting & Embedded Analytics** — executive/board reporting, embedded Power BI report pages, and self-service ad-hoc analysis for data analysts

The system ingests real-time and historical hospital data via HL7 FHIR interfaces and ADT feeds from EHR systems (Epic, Cerner/Oracle Health, MEDITECH), applies machine learning models, constraint-based optimization, and a fine-tuned large language model to produce actionable operational intelligence for hospital administrators, operations managers, department heads, and clinical informaticists.

**Out of scope:**
- Direct clinical diagnosis or treatment recommendations (this is an operational intelligence system, not a diagnostic device)
- Medication dosing or prescribing
- Billing, coding, and revenue cycle management (may integrate with existing systems but does not replace them)
- Patient-facing interfaces (PulseIQ is an internal operations tool for hospital staff)

### 1.3 Business Problem

Hospitals face persistent operational challenges that have direct clinical and financial consequences:

- **Overcrowding and long wait times.** Emergency department overcrowding is associated with increased 30-day mortality and is a well-documented patient safety concern.
- **Delayed discharges** that hold beds needed for incoming patients, compounding downstream bottlenecks.
- **Inefficient staffing** — both understaffing (safety risk, staff burnout) and overstaffing (unnecessary labor cost).
- **ICU bottlenecks** that delay transfers from the ED or general wards, cascading congestion throughout the facility.
- **Poor resource allocation** across beds, operating rooms, and specialized equipment.

These problems compound into higher operational costs, worse patient outcomes, and reduced patient and staff satisfaction. Most hospitals today manage these problems reactively — reading yesterday's numbers rather than anticipating tomorrow's demand.

**Research foundation for this approach:**

- Machine learning models for predicting hospital admissions from ED triage data have demonstrated 85–95% accuracy, with Random Forest and neural network approaches outperforming traditional statistical methods ([ScienceDirect systematic review, 2025](https://www.sciencedirect.com/science/article/pii/S2949761225000045); [PubMed, 2025](https://pubmed.ncbi.nlm.nih.gov/40206990/)).
- Hospital digital twin implementations have reduced emergency department wait times by 20–40% and increased patient throughput by 10–20% in documented deployments ([JMIR, 2026](https://www.jmir.org/2026/1/e98113); [Frontiers in Digital Health, 2025](https://www.frontiersin.org/journals/digital-health/articles/10.3389/fdgth.2025.1633539/full)).
- LightGBM and XGBoost models for length-of-stay prediction achieve R² scores of 0.75–0.77 and AUROC of 0.89–0.90 for binary extended-stay classification ([Journal of Hospital Management and Health Policy, 2025](https://journals.lww.com/jhmhp/fulltext/2025/06300/prediction_of_hospital_length_of_stay__leveraging.2.aspx)).
- OR-Tools-based constraint optimization for nurse scheduling, piloted at Hartford Hospital, produced 5–8% lower staffing costs alongside 8–25% better coverage of patient care needs and a 5% improvement in nurse satisfaction ([INFORMS Journal on Applied Analytics, 2024](https://pubsonline.informs.org/doi/10.1287/inte.2023.0071)).
- Retrieval-augmented generation grounded in clinical/operational guideline documents raised response accuracy from approximately 80% to 91% in a comparable clinical advice context, while responding faster than junior clinical staff ([systematic review, PLOS Digital Health](https://journals.plos.org/digitalhealth/article?id=10.1371%2Fjournal.pdig.0000877)).
- Cleveland Clinic's AI-powered operations command center pulls live cross-departmental data to predict staff shortages, OR backlogs, and ICU congestion before they occur, illustrating the operational pattern PulseIQ is designed to generalize.

### 1.4 Core Value Proposition

PulseIQ transforms historical and real-time hospital data into predictions, recommendations, simulations, and auditable decisions — closing the loop between "what happened" analytics and "what should we do next" decision support.

### 1.5 Target Users & Personas

| Persona | Role | Key Needs |
|---|---|---|
| **Operations Manager** (Primary) | Owns staffing, bed management, patient flow, day-to-day resource planning | Tomorrow's demand forecast, staffing recommendations, real-time bottleneck alerts, one-click optimization approval |
| **Hospital Administrator** | Strategic and budget-level decisions | Cost-impact analysis, capacity planning horizon (weeks/months), what-if scenario comparisons, executive summaries |
| **Department Head** | Runs a specific clinical department | Department-scoped KPIs, staff utilization, patient volume trends, department-level XAI explanations |
| **Emergency Department Manager** | Manages ED-specific flow and surge response | Real-time ED census, admission probability, diversion risk, boarding time |
| **Data Analyst / Clinical Informaticist** | Data governance, model validation, quality assurance | Model performance dashboards, data quality metrics, audit trails, feature drift monitoring |
| **Healthcare Consultant** (external, secondary) | Engagement-based operational assessment | Read-only access to benchmarking views, scenario simulation for engagement recommendations |
| **Compliance Officer / Auditor** | HIPAA and regulatory oversight | Immutable audit logs, PHI access reports, breach-detection dashboards |

### 1.6 Definitions, Acronyms, and Abbreviations

| Term | Definition |
|---|---|
| ADT | Admission, Discharge, Transfer — HL7 message category for patient movement events |
| ALOS | Average Length of Stay |
| AUROC | Area Under the Receiver Operating Characteristic curve |
| BAA | Business Associate Agreement (HIPAA) |
| CDS | Clinical Decision Support |
| DES | Discrete Event Simulation |
| ED | Emergency Department |
| ePHI | Electronic Protected Health Information |
| ESI | Emergency Severity Index (1–5 triage acuity scale) |
| FHIR | Fast Healthcare Interoperability Resources |
| HIPAA | Health Insurance Portability and Accountability Act |
| HL7 | Health Level Seven (healthcare data exchange standard) |
| ICU | Intensive Care Unit |
| LACE+ | Readmission risk index (Length of stay, Acuity, Comorbidity, ED visits) |
| LOS | Length of Stay |
| LWBS | Left Without Being Seen |
| MEWS | Modified Early Warning Score |
| MIP | Mixed Integer Programming |
| OR | Operating Room (context-dependent; also "Operations Research") |
| PHI | Protected Health Information |
| PSI | Population Stability Index (drift metric) |
| QLoRA | Quantized Low-Rank Adaptation (fine-tuning method) |
| RAG | Retrieval-Augmented Generation |
| RBAC | Role-Based Access Control |
| RPO / RTO | Recovery Point Objective / Recovery Time Objective |
| SHAP | SHapley Additive exPlanations |
| SOC 2 | Service Organization Control 2 (compliance framework) |
| SOP | Standard Operating Procedure |
| XAI | Explainable Artificial Intelligence |

### 1.7 References

- IEEE Std 830-1998, Recommended Practice for Software Requirements Specifications
- HIPAA Security Rule, 45 CFR Part 164, Subpart C
- FDA Clinical Decision Support Software Guidance (21st Century Cures Act, Section 3060)
- HL7 FHIR Release 4 (R4) Specification
- OWASP Top 10 (2021/2024)
- Research citations embedded throughout Section 1.3 and subsequent sections

---

## 2. System Architecture & Technical Overview

### 2.1 High-Level Architecture

PulseIQ uses a three-tier architecture with clear separation between presentation, application, and data layers.

```
┌─────────────────────────────────────────────────────────┐
│                   PRESENTATION TIER                      │
│  Next.js 14+ / TypeScript / Tailwind / shadcn/ui        │
│  React Query for server state / WebSocket for real-time  │
├─────────────────────────────────────────────────────────┤
│                   APPLICATION TIER                        │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │  FastAPI      │  │  ML Pipeline │  │  Optimization │  │
│  │  REST + WS    │  │  Inference   │  │  Engine       │  │
│  │  Gateway      │  │  Service     │  │  (OR-Tools)   │  │
│  └──────────────┘  └──────────────┘  └───────────────┘  │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │  RAG/LLM     │  │  Simulation  │  │  Event        │  │
│  │  Service      │  │  Engine      │  │  Processor    │  │
│  │  (LangGraph)  │  │  (Digital    │  │  (Real-time   │  │
│  │              │  │   Twin)      │  │   ingestion)  │  │
│  └──────────────┘  └──────────────┘  └───────────────┘  │
├─────────────────────────────────────────────────────────┤
│                     DATA TIER                            │
│  PostgreSQL (operational) │ pgvector (embeddings)        │
│  Redis (cache/sessions)   │ TimescaleDB (time-series)    │
│  Object Store (models/artifacts)                         │
│  Read Replica (BI workloads) ──► Power BI Service        │
└─────────────────────────────────────────────────────────┘
```

### 2.2 Integration Layer

**Inbound:**
- HL7 FHIR R4 REST API for EHR integration (Epic, Cerner/Oracle Health, MEDITECH)
- ADT feeds (A01 Admit, A02 Transfer, A03 Discharge, A08 Update) via HL7v2 MLLP or FHIR Subscriptions
- Batch CSV/SFTP ingestion for historical backfill and hospitals without real-time FHIR endpoints

**Outbound:**
- FHIR-compliant response payloads for interoperability
- Webhook notifications for downstream system integration
- Email/SMS alerts for critical operational thresholds
- BI tool export endpoints, with Power BI as the primary supported integration (see [Section 2.7](#27-power-bi-integration-architecture) and Module 9)

### 2.3 Data Flow Pipeline

```
EHR/ADT Systems ──► FHIR Adapter ──► Event Processor ──► PostgreSQL
                                           │
                                    ┌──────┴──────┐
                                    ▼              ▼
                              TimescaleDB     Feature Store
                             (time-series)    (ML features)
                                    │              │
                                    ▼              ▼
                              Dashboard       ML Inference
                              (real-time)     (predictions)
                                                   │
                                              ┌────┴────┐
                                              ▼         ▼
                                         Optimizer   Simulator
                                        (OR-Tools)  (Digital Twin)
```

### 2.4 Service Communication

| Pattern | Technology | Use Case |
|---|---|---|
| Synchronous | REST (FastAPI) | CRUD operations, dashboard queries |
| Asynchronous | Redis pub/sub + Celery | ML inference jobs, simulation runs, report generation |
| Real-time | WebSocket | Live dashboard updates, alert streaming |
| Internal | gRPC | Low-latency communication between ML inference and optimization services |

### 2.5 Deployment Architecture

- **Containerization:** Docker Compose for development; Kubernetes for production orchestration
- **Frontend:** Vercel (edge-deployed, CDN-backed)
- **Backend:** Railway or AWS ECS/EKS with auto-scaling
- **Database:** Managed PostgreSQL (Supabase or AWS RDS) with read replicas
- **CI/CD:** GitHub Actions → Docker build → staging → production, blue-green deployment strategy

### 2.6 AI/LLM Architecture — Self-Hosted Open Models

PulseIQ uses exclusively **self-hosted, open-weight models** rather than external AI API providers. This is a deliberate architectural decision: since PHI never leaves the hospital's own infrastructure boundary, this eliminates the need for a Business Associate Agreement with an external AI vendor and represents the strongest achievable HIPAA compliance posture for the AI components of the system.

**Model stack:**

| Component | Model | Size | Purpose |
|---|---|---|---|
| Primary conversational LLM | Fine-tuned Mistral Small 4 (base: Apache 2.0) | 24B parameters | Chat assistant, RAG-grounded responses, complex operational analytics |
| Embedding model | BGE-large-en-v1.5 | 335M parameters | Vector embeddings for RAG retrieval pipeline |
| Inference server (production) | vLLM | — | Model serving with continuous batching and multi-GPU tensor parallelism |
| Inference server (development) | Ollama | — | Local development and testing on Apple Silicon/CPU |
| Orchestration | LangGraph + LangChain | — | RAG pipeline construction, agentic workflows |
| Vector store | pgvector | — | Embedding storage, co-located with primary PostgreSQL instance |

**Rationale for base model and inference server choice:**

Mistral Small 4 (24B) was selected over larger models such as Llama 4 Maverick (400B) because a fine-tuned 24B model specialized on hospital operations data outperforms a general-purpose model many times its size on in-domain tasks, while being dramatically cheaper to train (fits on a single A100 80GB GPU) and cheaper to serve in production (runs on 1–2 A10G GPUs). Mistral's Apache 2.0 license imposes no restrictions on fine-tuned derivatives. In benchmarked medical RAG comparisons, Llama-family models showed the strongest raw baseline performance, but the gap closes substantially — and often reverses — once a smaller model is fine-tuned on domain-specific data ([Qwen2.5:7b RAG accuracy study](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12292519/)).

vLLM was selected over Ollama for production serving because it delivers approximately 793 tokens/second versus Ollama's approximately 41 tokens/second under load, serves roughly 5x more concurrent users on identical hardware, supports multi-GPU tensor parallelism (which Ollama does not), and uses continuous batching so throughput scales with concurrent request volume rather than degrading under a sequential queue ([vLLM vs Ollama production benchmark, 2026](https://tech-insider.org/vllm-vs-ollama-2026/)). Ollama remains the right tool for local development due to its first-class Apple Silicon support.

The fine-tuning methodology, training data composition, and evaluation criteria for this model are fully specified in [Section 7.4](#74-fine-tuned-llm-specification).

### 2.7 Power BI Integration Architecture

PulseIQ's custom Next.js dashboard (Module 1) remains the primary, real-time operational interface — it is tightly coupled to the AI Assistant, Scenario Simulator, and custom KPI alerting logic in ways that are impractical to reproduce natively in Power BI. Power BI is layered alongside it as a **secondary reporting and self-service BI tier**, addressing use cases the custom dashboard does not: executive/board-level scheduled reporting, native drill-through/Q&A exploration for stakeholders already standardized on Power BI, and ad-hoc analysis by data analysts blending PulseIQ data with other hospital systems (finance, HR/payroll).

```
                          ┌───────────────────────────────┐
                          │   PostgreSQL Primary (writes)  │
                          └───────────────┬────────────────┘
                                          │ streaming replication
                                          ▼
                          ┌───────────────────────────────┐
                          │  Read Replica (BI workloads)   │
                          │  De-identified / RLS-scoped     │
                          │  views only                     │
                          └───────┬───────────────┬─────────┘
                                  │                │
                          DirectQuery         Import (scheduled
                          (near-real-time      refresh, aggregate/
                           operational          historical tables)
                           tables)
                                  │                │
                                  └───────┬────────┘
                                          ▼
                          ┌───────────────────────────────┐
                          │        Power BI Service         │
                          │  (Row-Level Security enforced)  │
                          └───────┬───────────────┬─────────┘
                                  │                │
                     Power BI Embedded      Power BI Desktop /
                     (iframe in Next.js      Service (analyst
                      frontend, Module 9)     self-service access)
```

- **Data access boundary:** Power BI never connects to the primary write database. A dedicated read replica exposes only de-identified or RLS-scoped views — raw PHI tables are not directly exposed to the BI layer.
- **Storage mode:** Hybrid ("dual") approach — DirectQuery for near-real-time operational tables (current census, today's admissions) where some query latency against the replica is acceptable, and Import mode with scheduled refresh for historical/aggregate tables (monthly trends, YoY comparisons) to reduce database load and improve report responsiveness.
- **Embedding:** Power BI Embedded (via the Power BI REST API and an Azure AD service principal) renders specific report pages inside the Next.js frontend as an embedded component, generating scoped, time-limited embed tokens per user session — never sharing a single tenant-wide token across users.
- **Row-Level Security (RLS):** Power BI RLS roles mirror the RBAC matrix defined in [NFR-1.2](#nfr-12-access-controls) — a Department Head's embedded report shows only their department's rows, enforced at the Power BI dataset level in addition to the application's own RBAC.
- **Compliance implication:** Because PHI-derived data passes through Microsoft's Power BI service, this reintroduces a third-party PHI dependency that the self-hosted LLM stack (Section 2.6) deliberately avoided. A signed Business Associate Agreement with Microsoft (covered under the Microsoft 365/Azure BAA) is a hard prerequisite before any production PHI-derived data reaches Power BI. This is tracked as [NFR-1.4](#nfr-14-business-associate-agreements).

### 2.8 Security Architecture Overview

Full detail is provided in [Section 4.2](#42-nfr-2-security). At the architectural level: TLS 1.3 for all data in transit, AES-256 encryption at rest for all PHI, OAuth 2.0 + OIDC for authentication, RBAC for authorization, immutable audit logging on all PHI access events, and three-tier network segmentation (public, private, isolated database tier).

---

## 3. Functional Requirements

### Module 1: Hospital Operations Dashboard

**FR-1.1 Real-Time KPI Cards**

| KPI | Data Source | Refresh Rate | Threshold Alerts |
|---|---|---|---|
| Admissions Today | ADT A01 events | Real-time (WebSocket) | >120% of daily average |
| Bed Occupancy Rate | Bed census / total beds | 5-min intervals | >85% warning, >95% critical |
| ICU Occupancy Rate | ICU census / ICU capacity | 5-min intervals | >80% warning, >90% critical |
| Average Wait Time | Triage timestamp → disposition | 15-min rolling | >60min warning, >120min critical |
| Average Length of Stay | Admit → discharge delta | Hourly recalc | >department benchmark |
| Doctor Utilization | Appointments + procedures / available hours | Hourly | <60% underutilized, >90% overloaded |
| Readmission Rate (30-day) | Readmit events within 30-day window | Daily batch | >national benchmark (15.6%) |
| ED Left Without Being Seen | LWBS events / total ED arrivals | Real-time | >2% triggers alert |

**FR-1.2 Interactive Visualizations**

- **Admissions Trend:** Time-series line chart (hourly/daily/weekly/monthly toggle), overlaid with Prophet forecast band (80% confidence interval)
- **Occupancy Heatmap:** Department × hour-of-day matrix, color-coded by occupancy percentage; clickable cells drill into department detail
- **Department Performance Radar:** Multi-axis radar chart comparing departments across throughput, wait time, LOS, satisfaction, readmission rate
- **Wait Time Distribution:** Histogram with kernel density estimate, split by triage acuity level (ESI 1–5)
- **Patient Flow Sankey:** Interactive Sankey diagram showing volume flow from Arrival → Triage → Department → Ward/ICU → Discharge/Transfer, with edge thickness proportional to patient volume and click-to-filter on any node

**FR-1.3 Filtering & Drill-Down**

- Global filters: date range, department, acuity level, insurance type, attending physician
- All charts respond to global filters synchronously
- Click-to-drill on any visualization opens a contextual detail panel
- Export any view as PNG, PDF, or CSV

---

### Module 2: Patient Flow Analytics

**FR-2.1 Patient Journey Tracking**

Each patient is tracked through defined stages with timestamps:

```
Arrival → Registration → Triage → Assessment → Department Assignment →
Treatment → Ward/ICU Placement → Monitoring → Discharge Planning →
Discharge/Transfer
```

Each stage transition is recorded as an event with: `patient_id`, `from_stage`, `to_stage`, `timestamp`, `department`, `attending_provider`, `notes`.

**FR-2.2 Flow Metrics Engine**

| Metric | Calculation | Granularity |
|---|---|---|
| Stage Throughput | Patients completing stage per hour | Per-stage, per-department |
| Stage Dwell Time | Median time spent in each stage | Per-stage, per-acuity |
| Bottleneck Score | (Inflow rate − Outflow rate) / Capacity | Per-stage, real-time |
| Transfer Delay | Time between transfer order and actual move | Per-department pair |
| Boarding Time | ED disposition → inpatient bed assignment | Per-patient, aggregated |
| Turnaround Time | Arrival → Discharge for completed encounters | Per-department, per-DRG |
| Bed Turnover Rate | Discharges / Available beds per day | Per-unit |

**FR-2.3 Bottleneck Detection & Alerts**

- The system automatically identifies stages where dwell time exceeds 1.5× the 30-day rolling median
- Visual bottleneck indicator (red pulsing node) on the patient flow Sankey diagram
- Alert pushed to the operations manager with: bottleneck location, current queue depth, estimated clear time, suggested actions
- Historical bottleneck pattern analysis surfaces recurring patterns (e.g., "This bottleneck occurs every Monday 2–4pm in Orthopedics")

**FR-2.4 Cohort Analysis**

- Filter patient journeys by diagnosis group (ICD-10), age bracket, acuity level, insurance, or admission type (emergency/elective/transfer)
- Compare flow patterns between cohorts side-by-side
- Identify which cohorts consistently experience longer boarding times or transfer delays

---

### Module 3: Predictive Analytics

**FR-3.1 Admission Forecast Model**

- **Input features:** Historical admissions (3+ years), day-of-week, month, holidays, weather data, local event calendar, flu/respiratory season indicators, ED census trend
- **Output:** Predicted admission count with confidence intervals
- **Horizons:** Hourly (next 24h), daily (next 7d), weekly (next 4w)
- **Algorithm:** Fine-tuned Prophet (primary) + LSTM ensemble (secondary), with automatic model selection based on rolling MAPE
- **Accuracy target:** MAPE < 10% on daily forecast, < 15% on hourly
- **Retraining:** Automated weekly retraining with drift detection (PSI > 0.2 triggers immediate retrain)

**FR-3.2 Bed Occupancy Prediction**

- **Input:** Current census, scheduled admissions, predicted admissions (FR-3.1), predicted discharges (FR-3.4), scheduled surgeries, historical occupancy patterns
- **Output:** Predicted occupancy percentage per unit (ED, ICU, Medical, Surgical, Pediatric, etc.) at 24h, 48h, 72h horizons
- **Algorithm:** XGBoost regression with time-series features
- **Accuracy target:** MAE < 5 percentage points
- **Alert:** If predicted occupancy > 90% within 24h, trigger a capacity warning

**FR-3.3 Length of Stay Prediction**

- **Input:** Patient demographics (age, gender), diagnosis (ICD-10), comorbidity index (Charlson/Elixhauser), admission type, admitting department, vitals at admission, lab results, surgical procedure codes, insurance type
- **Output:** Predicted LOS in days (regression) plus a risk category (Short <3d, Medium 3–7d, Long 7–14d, Extended >14d)
- **Algorithm:** LightGBM (regression) + CatBoost (classification), trained on historical discharge data
- **Accuracy target:** R² > 0.75 for regression, AUROC > 0.85 for classification
- **Timing:** Prediction generated at admission, updated every 12h with new clinical data

**FR-3.4 High-Risk Patient Identification**

- **Readmission risk:** Predict 30-day readmission probability using LACE+ index features plus ML enhancement; flag patients with >30% probability
- **ICU transfer risk:** Predict unplanned ICU transfer within 24h using vitals trajectory, lab trends, and Modified Early Warning Score (MEWS); flag patients with >25% probability
- **Extended stay risk:** Flag patients whose predicted LOS exceeds DRG-expected LOS by more than 50%
- **Algorithm:** Random Forest (readmission), CatBoost (ICU transfer)
- **Output:** Risk score (0–100), risk category (Low/Medium/High/Critical), top contributing factors via SHAP

---

### Module 4: Resource Optimization

**FR-4.1 Staffing Optimizer**

- **Input:** Predicted patient volume (FR-3.1/3.2), acuity distribution, staff skill matrix, labor contract constraints (maximum consecutive shifts, minimum rest hours, certifications), historical staff-to-patient ratios by unit
- **Output:** Recommended staffing plan per unit per shift — number of RNs, LPNs, CNAs, attending physicians, residents
- **Objective function:** Minimize (weighted wait time + overtime cost + agency nurse cost), subject to: minimum nurse-to-patient ratios (e.g., ICU 1:2, Med/Surg 1:5), maximum consecutive work hours, skill coverage requirements, and budget ceiling
- **Solver:** Google OR-Tools CP-SAT for constraint satisfaction; linear programming for cost optimization
- **Output format:** Shift schedule grid with confidence level, cost estimate, and comparison to current staffing

**FR-4.2 Bed Allocation Optimizer**

- **Input:** Current bed census, predicted admissions/discharges, scheduled surgeries, bed types (standard, monitored, isolation, ICU), cleaning/turnover times, patient transfer preferences
- **Output:** Optimal bed assignment recommendations and preemptive bed reservations for predicted admissions
- **Solver:** Mixed Integer Programming (MIP) via OR-Tools
- **Constraints:** Infection control isolation requirements, gender-based room assignment policies, equipment availability (telemetry, ventilator), proximity to nursing station for high-acuity patients

**FR-4.3 OR (Operating Room) Scheduling Optimizer**

- **Input:** Surgical case list, estimated procedure durations, surgeon availability, anesthesiologist availability, equipment requirements, post-op bed availability (ward vs. ICU), patient priority/urgency
- **Output:** Optimized daily OR schedule maximizing utilization while minimizing overtime and cancellations
- **Solver:** OR-Tools with column generation for large-scale scheduling
- **Constraints:** Buffer times between cases, emergency slot reservation (at least one OR kept available), equipment sterilization turnaround

**FR-4.4 Optimization Dashboard**

- Side-by-side comparison of current plan vs. optimized recommendation
- Cost impact analysis projecting savings from optimized staffing/scheduling
- Sensitivity analysis showing how recommendations change if demand shifts ±10% or ±20%
- One-click approval workflow: operations manager reviews, approves, and the system pushes the plan to the scheduling system

---

### Module 5: AI Decision Assistant

**FR-5.1 Conversational Interface**

- Chat-based UI embedded in the platform (persistent sidebar and full-page mode)
- Supports natural language queries about hospital operations in real time
- Maintains conversation context within a session (multi-turn dialogue)
- Suggested prompts based on current dashboard state (e.g., "ICU occupancy is at 92% — ask me why")
- Query history with search, bookmarking, and sharing to other users

**FR-5.2 Query Categories & Response Patterns**

| Query Type | Example | Response Structure |
|---|---|---|
| Diagnostic | "Why is the ED overloaded right now?" | Root cause analysis → contributing factors ranked by impact → supporting data → recommendations |
| Predictive | "What will ICU occupancy look like tomorrow?" | Forecast value + confidence interval → key drivers → comparison to last week/month |
| Prescriptive | "How should I staff the night shift?" | Optimization result → rationale → cost comparison → trade-offs |
| Comparative | "How does this Monday compare to last Monday?" | Side-by-side metrics → significant deltas highlighted → causal hypotheses |
| Exploratory | "Which department has the worst boarding times?" | Ranked list → trend direction → drill-down prompt |
| Policy | "What is our discharge protocol for pneumonia patients?" | RAG-retrieved policy text → source document citation → last update date |

**FR-5.3 RAG Pipeline Architecture**

- **Document ingestion:** Hospital SOPs, clinical guidelines, discharge protocols, staffing policies, and accreditation standards (PDF, DOCX, HTML) are chunked (512 tokens, 50-token overlap), embedded via BGE-large-en-v1.5, and stored in pgvector
- **Retrieval:** Hybrid search combining semantic similarity (cosine, top-k=10) and BM25 keyword matching, fused via reciprocal rank fusion, then reranked via cross-encoder to the top 5 context passages
- **Generation:** The fine-tuned Mistral Small 4 model receives a system prompt (role and guardrails), retrieved context, conversation history, and the user query, and generates a grounded response with inline citations
- **Guardrails:**
  - Responses must cite source documents; no unsourced clinical claims are permitted
  - If retrieval relevance confidence is below 0.6, the assistant responds: "I don't have sufficient information to answer that. Here's what I found that's closest: [partial context]"
  - The assistant never recommends specific clinical treatments or drug dosages — its scope is operational, not clinical
  - PHI is redacted from conversation logs (analytics on interaction patterns are retained; identifiers are stripped)

**FR-5.4 Actionable Recommendations Engine**

When the assistant identifies an operational issue, it generates a structured recommendation object, for example:

```json
{
  "issue": "ED overcrowding",
  "severity": "critical",
  "root_causes": [
    {"factor": "Admissions 24% above average", "impact": 0.35},
    {"factor": "Orthopedic ward at 100% capacity", "impact": 0.28},
    {"factor": "ICU transfer backlog (4 patients waiting)", "impact": 0.22},
    {"factor": "Nursing staff 15% below target", "impact": 0.15}
  ],
  "recommendations": [
    {"action": "Deploy 3 additional nurses from float pool", "impact": "Reduce wait time ~18min", "cost": "$1,200/shift"},
    {"action": "Expedite 5 discharge-ready patients in Ortho", "impact": "Free 5 beds within 2h", "cost": "None"},
    {"action": "Divert elective admissions to partner facility", "impact": "Reduce inflow 30%", "cost": "Revenue loss ~$8,500"}
  ],
  "confidence": 0.87
}
```

- Each recommendation links to the relevant optimizer (Module 4) or simulator (Module 6) for validation
- Operations managers can approve, modify, or dismiss each recommendation
- Approved actions are logged with outcome tracking for a recommendation-quality feedback loop

**FR-5.5 Proactive Alerts**

- The assistant continuously monitors all predictive models and threshold alerts
- When a critical condition is detected or predicted, it proactively pushes a notification — in-app banner, plus optional email, SMS, or pager integration via configurable notification channels
- Alert suppression rules prevent duplicate alerts within a configurable cooldown window (default 30 min), with an escalation chain if unacknowledged within 15 min

---

### Module 6: Scenario Simulator ("What-If" Engine)

**FR-6.1 Scenario Definition Interface**

Users define scenarios by adjusting one or more operational variables:

| Variable Category | Adjustable Parameters | Range |
|---|---|---|
| Capacity | ICU beds, ward beds, ED bays, OR rooms | ±50% of current |
| Staffing | Nurses, physicians, specialists per unit | ±50% of current |
| Demand | Admission rate, elective surgery volume, transfer volume | ±50% of current |
| Policy | Discharge criteria strictness, boarding time limits, diversion thresholds | Categorical toggles |
| External | Flu season surge, mass casualty event, facility closure | Predefined event templates |

- Multi-variable scenarios allow simultaneous adjustment of multiple parameters
- Scenarios can be saved, named, and versioned for later comparison

**FR-6.2 Simulation Engine**

- **Method:** Discrete Event Simulation (DES) using SimPy or a custom engine
- **Process:** Patient entities flow through the modeled hospital system (arrival → triage → treatment → disposition) with stochastic service times drawn from historical distributions
- **Simulation run:** Monte Carlo with 1,000 iterations per scenario to produce confidence intervals
- **Speed:** A single scenario completes within 30 seconds (target), with a progress indicator shown
- **Calibration:** Simulation parameters are auto-calibrated against the last 90 days of actual hospital data, with a calibration (goodness-of-fit) score displayed to the user

**FR-6.3 Impact Metrics Output**

Each scenario produces a results dashboard, for example:

| Metric | Baseline (Current) | Scenario | Delta | Confidence Interval |
|---|---|---|---|---|
| Avg ED Wait Time | 47 min | 38 min | −19% | [35, 42] min |
| Bed Occupancy | 88% | 79% | −9pp | [76%, 82%] |
| ICU Occupancy | 91% | 82% | −9pp | [78%, 86%] |
| Patient Throughput | 142/day | 168/day | +18% | [161, 175] |
| Avg LOS | 4.2 days | 3.9 days | −7% | [3.7, 4.1] |
| Staffing Cost | $84K/day | $91K/day | +8% | [$88K, $94K] |
| Boarding Hours | 312/day | 198/day | −37% | [180, 220] |

**FR-6.4 Scenario Comparison**

- Compare up to 4 scenarios side-by-side in a comparison matrix
- Radar chart overlay showing relative performance across all metrics
- Cost-benefit summary (e.g., "Scenario B reduces wait time by 19% at $7K/day additional cost vs. Scenario A which reduces wait time by 12% at $3K/day")
- Auto-generated executive summary via the fine-tuned LLM, in paragraph form for non-technical stakeholders

**FR-6.5 Scenario Templates**

Pre-built, editable templates for common what-if questions:
- Flu season surge (+30% respiratory admissions)
- Mass casualty event (50 simultaneous ED arrivals)
- Ward closure for renovation (remove N beds for M weeks)
- New service line addition (e.g., cardiac surgery program)
- Budget cut (reduce staffing by X%)

---

### Module 7: Explainable AI (XAI)

**FR-7.1 Model Transparency Layer**

Every prediction produced by Modules 3 and 4 includes an explanation package, for example:

```json
{
  "prediction": {
    "model": "los_prediction_lightgbm_v2.3",
    "value": 6.2,
    "unit": "days",
    "confidence": 0.82
  },
  "explanation": {
    "method": "SHAP (TreeExplainer)",
    "top_features": [
      {"feature": "primary_diagnosis", "value": "Hip Replacement (ICD-10: Z96.64)", "shap_value": 1.8, "direction": "increases LOS"},
      {"feature": "age", "value": 74, "shap_value": 0.9, "direction": "increases LOS"},
      {"feature": "comorbidity_index", "value": 5, "shap_value": 0.7, "direction": "increases LOS"},
      {"feature": "admission_type", "value": "elective", "shap_value": -0.6, "direction": "decreases LOS"},
      {"feature": "current_bed_occupancy", "value": "88%", "shap_value": 0.3, "direction": "increases LOS"}
    ],
    "base_value": 3.1,
    "narrative": "This patient's predicted stay of 6.2 days is driven primarily by the hip replacement procedure (+1.8 days above average), advanced age of 74 (+0.9 days), and high comorbidity burden (+0.7 days). The elective admission type partially offsets this (-0.6 days) as elective patients tend to have shorter stays than emergency admissions."
  }
}
```

**FR-7.2 Visualization Components**

- **SHAP Waterfall Plot:** Per-prediction breakdown showing how each feature pushes the prediction from the base value
- **SHAP Beeswarm Plot:** Global feature importance across all predictions
- **SHAP Dependence Plots:** How a single feature's effect varies across its range (e.g., age vs. LOS impact, capturing non-linear relationships)
- **Force Plot:** Interactive horizontal bar showing the push/pull of features for a single prediction

All plots are interactive: hover for values, click to drill into feature details.

**FR-7.3 Natural Language Explanations**

Every SHAP explanation is automatically converted into a human-readable narrative by the fine-tuned LLM, calibrated to the target audience:

- **Operations Manager:** Focus on actionable factors (e.g., "High occupancy in the admitting ward is adding 0.3 days to predicted stays — consider accelerating discharges")
- **Department Head:** Focus on clinical drivers (e.g., "Comorbidity burden is the second-largest factor — patients with Charlson index > 4 average 2.1 days longer")
- **Administrator:** Focus on system-level patterns (e.g., "Elective admissions consistently show 0.6 days shorter stays — increasing elective share could reduce average LOS")

**FR-7.4 Model Performance Dashboard**

- Per-model metrics tracked over time: AUROC, MAPE, R², precision, recall, F1
- Prediction vs. actual scatter plots, updated daily
- Drift detection via Population Stability Index (PSI) and feature-level drift monitoring
- Alerts when model performance degrades below threshold (e.g., MAPE > 15%)
- Model versioning with side-by-side metric comparison across versions

**FR-7.5 Audit Trail**

- Every prediction is logged with model version, input features, output, explanation, timestamp, and requesting user
- The audit log is queryable for compliance reviews and supports retrospective "why was this prediction made?" analysis
- Retention: configurable, default 7 years (HIPAA requirement)

---

### Module 8: Digital Twin

**FR-8.1 Hospital Model Definition**

The digital twin is a virtual replica of the physical hospital, modeled as a hierarchy:

```
Hospital
├── Department (ED, ICU, Medical, Surgical, Pediatric, OB/GYN, ...)
│   ├── Unit / Ward
│   │   ├── Room
│   │   │   ├── Bed (type, equipment, status)
│   │   │   └── Equipment (ventilator, monitor, ...)
│   │   ├── Staff (assigned nurses, physicians)
│   │   └── Patients (current census with anonymized profiles)
│   └── Metrics (capacity, occupancy, throughput, wait time)
├── Operating Rooms
│   ├── OR Suite (equipment, specialization)
│   └── Schedule (cases, times, teams)
├── Support Services
│   ├── Lab (turnaround times, queue depth)
│   ├── Radiology (scanner availability, queue)
│   ├── Pharmacy (fill times)
│   └── Transport (wheelchair/stretcher availability)
└── Global State
    ├── Total census
    ├── Staffing levels
    └── Active alerts
```

**FR-8.2 State Synchronization**

- The digital twin's state is synchronized with the real hospital via the FHIR/ADT feed every 5 minutes
- Delta sync updates only changed entities, not a full reload
- A sync lag indicator on the UI shows freshness (e.g., "Twin last synced 3 min ago")
- A manual sync trigger is available to operations managers
- Conflict resolution rule: the real hospital state always wins

**FR-8.3 Twin Visualization**

- Interactive 2D floor plan view showing real-time bed status (occupied/available/cleaning/blocked), color-coded
- Department-level summary cards with live metrics
- Patient flow animation showing movement of patients through departments over a replayable window of recent hours
- Heatmap overlay for occupancy intensity, wait time hotspots, and staffing density

**FR-8.4 Simulation on Twin**

- The Scenario Simulator (Module 6) runs against the digital twin's current state, not against abstract parameters
- "Fork the twin": create a snapshot of the current hospital state, apply scenario changes, and run the simulation forward
- Compare the forked twin's outcome against the current trajectory
- Multiple forks can run in parallel for scenario comparison

**FR-8.5 Temporal Navigation**

- Replay past hospital states: select any historical date/time and the twin reconstructs that state from the event log
- Supports post-incident analysis (e.g., "Show me the hospital state at 2pm last Tuesday when the ED went on diversion")
- Fast-forward: project the current state forward N hours using the predictive models
- Timeline scrubber with key event markers (surges, diversions, code activations)

**FR-8.6 Integration with Other Modules**

- **Dashboard (M1):** The twin provides the spatial context behind KPI numbers
- **Patient Flow (M2):** The twin visualizes the physical path patients take
- **Predictive (M3):** The twin shows where predicted bottlenecks will physically occur
- **Optimization (M4):** The twin shows the before/after of optimization recommendations spatially
- **AI Assistant (M5):** Can query the twin state (e.g., "How many isolation beds are available in Building A?")
- **XAI (M7):** The twin provides contextual features (occupancy, proximity) that feed into predictions

---

### Module 9: Power BI Reporting & Embedded Analytics

**FR-9.1 Standalone Power BI Desktop Dashboard**

Alongside the embedded/in-app reporting described below, PulseIQ ships a **standalone Power BI Desktop dashboard** (`.pbix`) as a first-class deliverable — a full, hand-built Power BI file that a hospital administrator or analyst can open directly in Power BI Desktop, independent of the web application.

- **Purpose:** Serve stakeholders who work primarily in Power BI Desktop rather than a browser — hospital executives, board members, external healthcare consultants, and analysts who want to build their own visuals on top of PulseIQ's data model without touching the web app at all
- **Contents:** Multi-page `.pbix` report covering the same domains as the report catalog (FR-9.4) — operations overview, department scorecards, financial/revenue analytics, and model governance — built with native Power BI visuals (matrix tables, KPI cards, ribbon charts, decomposition trees, and a Q&A visual for natural-language exploration)
- **Data model:** The `.pbix` ships with its own semantic model (star schema: fact tables for encounters, bed-days, and staffing, dimension tables for department, provider, time, and diagnosis) built on top of the curated `bi` schema views ([Section 5.4](#54-bi-read-replica-views-power-bi)) — the same governed layer used by embedded reports, so the desktop file and the in-app reports never drift into inconsistent numbers
- **Connectivity:** Ships pre-configured for DirectQuery against the BI read replica for hospitals with live PulseIQ deployments, and with an Import-mode fallback (scheduled `.pbix` refresh via a Power BI Gateway) for stakeholders who only need periodic snapshots rather than a live connection
- **Distribution:** Published to the hospital's Power BI Service workspace as the source of truth; individual stakeholders can also download the `.pbix` file directly for fully offline, local editing when a live connection isn't required (using an Import-mode snapshot, never a live PHI connection, for any file that leaves the hospital's managed environment)
- **Versioning:** The `.pbix` is version-controlled (Power BI Desktop's `.pbix` files are tracked in source control alongside a changelog); updates to the semantic model or visuals go through the same data-steward sign-off as any other Power BI asset ([FR-9.7](#fr-97-governance--access-boundary))
- **Relationship to embedded analytics:** The standalone dashboard and the in-app embedded reports (FR-9.5) are two consumption modes over the *same* governed semantic layer — a hospital administrator can start in the web app's embedded view for day-to-day monitoring and open the full `.pbix` in Power BI Desktop when they need deeper, unrestricted exploration (custom measures, additional visuals, export to PowerPoint for board decks)

**FR-9.2 Read Replica & Data Exposure**

- A dedicated PostgreSQL read replica is provisioned exclusively for BI workloads, kept isolated from the primary write path so BI query load never affects operational transaction performance
- Only curated, purpose-built views are exposed to Power BI — no direct table access to raw PHI tables. Views apply de-identification (Safe Harbor method, consistent with [NFR-1.1](#nfr-11-phi-handling)) wherever the report's purpose does not require patient-level identifiers
- Views requiring patient-level detail (e.g., a case-level LOS report for a department head) apply row-level scoping consistent with the requesting role

**FR-9.3 Storage Mode Strategy**

| Data Category | Storage Mode | Rationale |
|---|---|---|
| Current-day operational metrics (census, admissions today, live occupancy) | DirectQuery | Must reflect near-real-time state; acceptable to trade off Power BI's in-memory speed for freshness |
| Historical/aggregate tables (monthly trends, YoY comparisons, department benchmarks) | Import (scheduled refresh, default every 4 hours) | Faster report rendering, reduced load on the read replica for data that changes slowly |
| Mixed reports (e.g., a report combining live occupancy with historical benchmark lines) | Hybrid ("dual") tables | Only the visuals requiring live data hit the replica; static comparison data is served from the in-memory cache |

**FR-9.4 Report Catalog**

| Report | Audience | Refresh | Content |
|---|---|---|---|
| Executive Operations Summary | Hospital Administrator, Board | Weekly (scheduled email + on-demand) | Occupancy trends, financial impact of operational efficiency, readmission trends, YoY comparisons |
| Department Performance Scorecard | Department Head | Daily | Department-scoped KPIs, staffing cost trends, throughput vs. benchmark |
| Financial & Revenue Analytics | Hospital Administrator, Finance | Weekly | LOS impact on revenue, payer mix analysis, cost-per-case trends (blended with finance system data outside PulseIQ's own database) |
| Model Governance Report | Data Analyst, Clinical Informaticist | Daily | Prediction accuracy trends, drift summary, data quality scorecards — a Power BI-native complement to the in-app dashboard in [FR-7.4](#fr-74-model-performance-dashboard) |
| Ad-hoc Analyst Workspace | Data Analyst | On-demand (Power BI Desktop, live DirectQuery) | Unrestricted exploratory access to the curated view layer for questions not covered by a standing report |

**FR-9.5 Embedded Analytics in PulseIQ**

- Selected reports from the catalog (e.g., Department Performance Scorecard, Financial & Revenue Analytics) are embedded directly inside the Next.js frontend as a dedicated "Reports" section, using Power BI Embedded
- The backend requests a scoped, time-limited embed token per user session via the Power BI REST API (using an Azure AD service principal with least-privilege workspace access) — embed tokens are never shared across users or cached beyond their validity window
- Embedded reports respect Power BI Row-Level Security (RLS) roles that mirror the application's own RBAC matrix ([NFR-1.2](#nfr-12-access-controls)), so a Department Head viewing an embedded report sees only their department's data, consistent with what they see in the rest of PulseIQ
- Users with appropriate permissions can open any embedded report in full Power BI Service for deeper interactivity (drill-through, Q&A natural-language query, export to Excel)

**FR-9.6 Scheduled Distribution**

- Standing reports (Executive Operations Summary, Department Performance Scorecard) support scheduled distribution via Power BI's native subscription/email feature
- Distribution lists are managed by system administrators and audited the same as any other PHI-adjacent access channel ([NFR-1.3](#nfr-13-audit-logging))

**FR-9.7 Governance & Access Boundary**

- Power BI workspace access is provisioned per role, mapped to the same RBAC matrix used throughout PulseIQ — no user receives broader access via Power BI than they hold in the core application
- This applies equally to the standalone `.pbix` dashboard (FR-9.1): distribution of the file itself is tracked, and any copy exported for offline use is limited to Import-mode, de-identified snapshots rather than a live PHI connection
- All Power BI datasets, reports, workspaces, and distributed `.pbix` copies are inventoried in the system admin interface alongside other PulseIQ assets
- Any new report, dataset, or `.pbix` file connecting to the BI read replica requires data steward sign-off ([NFR-5.3](#nfr-53-data-governance)) to prevent uncontrolled proliferation of PHI-adjacent extracts

---

## 4. Non-Functional Requirements

### 4.1 NFR-1: HIPAA Compliance & Privacy

**NFR-1.1 PHI Handling**

- All 18 HIPAA identifiers are classified and tagged in the data model
- PHI at rest: AES-256 encryption (PostgreSQL TDE plus application-layer encryption for sensitive fields)
- PHI in transit: TLS 1.3 minimum, no fallback to older protocols
- PHI in use: memory-safe processing; PHI is never written to application logs or error traces
- A de-identification engine applies the Safe Harbor method (strip all 18 identifiers, generalize quasi-identifiers) for analytics and model training datasets

**NFR-1.2 Access Controls**

| Role | Dashboard | Patient Flow | Predictions | Optimizer | AI Chat | Simulator | XAI | Digital Twin | Power BI Reports | Admin |
|---|---|---|---|---|---|---|---|---|---|---|
| System Admin | Full | Full | Full | Full | Full | Full | Full | Full | Full | Full |
| Operations Manager | Full | Full | Full | Full | Full | Full | Full | Full | Full | None |
| Department Head | Own Dept | Own Dept | Own Dept | View | Full | Full | Own Dept | Own Dept | Own Dept (RLS) | None |
| ED Manager | ED Only | ED Only | ED Only | View | Full | ED Scenarios | ED Only | ED Only | ED Only (RLS) | None |
| Data Analyst | View | View | Full | View | Full | Full | Full | View | Full (self-service) | None |
| Auditor | Audit Logs | Audit Logs | Audit Logs | Audit Logs | Audit Logs | None | Audit Logs | None | Audit Logs | Audit |

- RBAC is implemented via OAuth 2.0 scopes plus a custom permission matrix
- Row-level security in PostgreSQL ensures department heads see only their department's patient data
- Break-the-glass emergency access requires mandatory justification logging and post-access review
- Session timeout: 15 minutes idle (configurable per role); forced re-authentication after 8 hours

**NFR-1.3 Audit Logging**

- Every PHI access event is logged: who, what, when, from where, and what action was taken
- The audit log is immutable (append-only table with a cryptographic hash chain)
- Log retention: 7 years minimum (6 years HIPAA requirement plus a 1-year buffer)
- Compliance officers can query the audit log via a dedicated UI
- Automated detection of suspicious access patterns: unusual hours, bulk data access, cross-department access

**NFR-1.4 Business Associate Agreements**

- A BAA is required with all infrastructure providers handling PHI (cloud hosting, managed database, backup provider)
- No PHI is transmitted to any third-party service without a signed BAA
- LLM inference is fully self-hosted, so no BAA is required for AI functionality — a key architectural advantage documented in [Section 2.6](#26-aillm-architecture--self-hosted-open-models)
- **Microsoft BAA for Power BI:** Because Module 9 ([Section 2.7](#27-power-bi-integration-architecture)) transmits PHI-derived, de-identified/RLS-scoped data to the Power BI service, a signed BAA with Microsoft (under the Microsoft 365/Azure Online Services Terms) is a hard prerequisite before Module 9 processes any production data. Unlike the self-hosted LLM stack, this is the one component of PulseIQ with a third-party PHI dependency, and it must be tracked and re-validated at each Microsoft agreement renewal

**NFR-1.5 Breach Notification**

- Automated breach detection covers anomalous access patterns, failed authentication spikes, and data exfiltration indicators
- Breach notification workflow: detection → containment → assessment → notification within 60 days (HIPAA requirement)
- An incident response playbook is integrated into the system admin interface

### 4.2 NFR-2: Security

**NFR-2.1 Authentication**

- OAuth 2.0 + OpenID Connect (OIDC) via Keycloak (self-hosted) or Auth0 (with BAA)
- Multi-factor authentication (MFA) is mandatory for all users
- SSO integration: SAML 2.0 support for hospital Active Directory / Azure AD federation
- API authentication uses short-lived JWT tokens (15-minute expiry) plus refresh tokens (24h, rotated on use)
- Service-to-service communication uses mTLS with certificate rotation every 90 days

**NFR-2.2 Network Security**

```
Internet ──► WAF (OWASP rules) ──► Load Balancer (TLS termination)
                                        │
                                   ┌────┴────┐
                                   ▼         ▼
                              Public DMZ   API Gateway
                             (Frontend)    (Rate limiting,
                                           Auth validation)
                                              │
                                         Private Subnet
                                    ┌────┬────┬────┬────┐
                                    │    │    │    │    │
                                   API  ML  Optim RAG  Sim
                                              │
                                        Isolated Subnet
                                    ┌────┬────┬────┐
                                    │    │    │    │
                                  PgSQL Redis vLLM Backup
```

- Three-tier network segmentation: public, private, and isolated (database)
- All inter-service communication occurs within the private subnet
- The database tier is accessible only from the application tier, with no direct internet access
- VPN is required for administrative access
- DDoS protection is applied at the WAF layer

**NFR-2.3 Application Security**

OWASP Top 10 mitigations:
- **SQL injection:** parameterized queries via SQLAlchemy ORM (no raw SQL)
- **XSS:** React's built-in escaping plus Content Security Policy headers
- **CSRF:** SameSite cookies plus CSRF tokens on state-changing requests
- **Prompt injection:** user input is sanitized before being placed in LLM context; the system prompt is isolated from user-controllable content

Additional controls:
- Automated dependency CVE scanning in CI/CD (Snyk/Trivy)
- Container image vulnerability scanning before deployment
- Annual third-party penetration testing

**NFR-2.4 Data Security**

- Encryption at rest: AES-256 for database, object storage, and backups
- Encryption in transit: TLS 1.3 for all connections
- Key management via HashiCorp Vault or AWS KMS, with regular key rotation
- Database backups are encrypted, stored in a separate geographic region, and restore-tested monthly
- Data retention policies are configurable per data type, with automated purging and an audit trail

### 4.3 NFR-3: Performance

**NFR-3.1 Response Time Targets**

| Operation | Target (P95) | Maximum (P99) |
|---|---|---|
| Dashboard page load | < 2s | < 4s |
| KPI card refresh | < 500ms | < 1s |
| Chart rendering | < 1s | < 3s |
| Predictive model inference | < 3s | < 5s |
| AI chat first token | < 2s | < 4s |
| AI chat full response | < 10s | < 20s |
| Optimization solve (staffing) | < 15s | < 30s |
| Scenario simulation (1000 runs) | < 30s | < 60s |
| RAG retrieval + response | < 5s | < 10s |
| Patient flow query | < 1s | < 2s |
| Digital twin state load | < 3s | < 5s |
| Report generation (PDF) | < 30s | < 60s |

**NFR-3.2 Throughput**

- Support 100 concurrent users with no degradation
- Support 500 concurrent users with graceful degradation (less than 2x latency increase)
- API rate limiting: 100 requests/min per user, 1,000 requests/min per department
- WebSocket connections: up to 200 simultaneous real-time dashboard sessions

**NFR-3.3 Data Volume**

- Support hospitals with up to 1,000 beds, 50,000 admissions/year, and 500,000 ED visits/year
- Historical data retained up to 10 years for training purposes; 3 years hot storage, remainder in cold archive
- Real-time event processing: up to 50 ADT events/second sustained, 200/second burst

### 4.4 NFR-4: Scalability & Availability

**NFR-4.1 Scalability**

- API servers auto-scale horizontally from 2 to 8 instances based on CPU/memory utilization
- ML inference auto-scales GPU capacity based on inference queue depth
- Database read replicas serve dashboard queries; the primary handles writes
- Redis cluster caches session data, computed KPIs, and frequently accessed predictions
- Celery workers auto-scale based on background job queue length

**NFR-4.2 Availability**

- Target uptime: 99.9% (< 8.76 hours downtime/year)
- Zero-downtime deployments via blue-green or rolling strategy
- Automated database failover with < 30s Recovery Time Objective (RTO)
- Recovery Point Objective (RPO): < 5 minutes via continuous WAL archiving
- Disaster recovery: cross-region backups, full system recoverable within 4 hours
- Graceful degradation: if ML services are unavailable, the dashboard and historical analytics continue to function

**NFR-4.3 Monitoring & Observability**

- Application metrics via Prometheus + Grafana (request latency, error rates, throughput, saturation)
- Log aggregation via ELK stack or Loki, with structured JSON logging and correlation IDs across services
- Distributed tracing via OpenTelemetry across all services
- Alerting integration with PagerDuty/Opsgenie for infrastructure and application alerts
- Health check endpoint (`/health`) on every service, polled every 30s by the load balancer
- ML model monitoring dashboards for prediction distribution drift, feature drift, and accuracy decay

### 4.5 NFR-5: Regulatory & Compliance

**NFR-5.1 FDA Clinical Decision Support**

PulseIQ operates as a non-device CDS under FDA guidance (21st Century Cures Act, Section 3060):
- It displays the basis for recommendations (SHAP explanations), enabling independent clinician/administrator review rather than blind acceptance
- It does not make autonomous clinical decisions — all outputs are recommendations requiring human approval
- It is intended for operational decisions (staffing, beds, flow), not direct clinical treatment decisions

If any future module is extended into clinical diagnosis or treatment recommendation, this boundary is a hard product-scope constraint: such an extension would trigger FDA 510(k) premarket review requirements and must not be undertaken without a corresponding regulatory strategy.

**NFR-5.2 SOC 2 Type II**

- Trust service criteria: Security, Availability, and Confidentiality
- Annual audit by an independent third-party firm
- Controls mapped to access management, change management, incident response, encryption, and monitoring

**NFR-5.3 Data Governance**

- Data quality scoring across completeness, accuracy, timeliness, and consistency, measured per data source
- Data lineage tracking so any dashboard metric can be traced back to its source system and transformation logic
- Master data management for canonical patient, provider, and location entities with conflict resolution
- A designated data steward role owns data quality per department

---

## 5. Data Model

### 5.1 Core Entities (Entity Relationship Summary)

```
patients ──────────────── encounters ──────────────── encounter_events
  │ PK: patient_id          │ PK: encounter_id          PK: event_id
  │ mrn (encrypted)         │ FK: patient_id            FK: encounter_id
  │ demographics            │ admission_datetime        event_type (enum)
  │ insurance               │ discharge_datetime        from_stage
  └─────────────────────    │ department_id             to_stage
                            │ attending_provider_id     timestamp
departments ───────────── │ admission_type            location_id
  PK: department_id        │ diagnosis_codes[]         notes
  name                     │ drg_code
  type (ED/ICU/Med/Surg)   │ predicted_los           predictions
  capacity                 │ actual_los                PK: prediction_id
  parent_department_id     └──────────────────         FK: encounter_id
                                                       model_id
beds ──────────────────── staff ────────────────────   model_version
  PK: bed_id                PK: staff_id              prediction_type
  FK: department_id          name                      value
  room_number               role (RN/LPN/MD/...)      confidence
  bed_type                  department_id              shap_explanation (JSONB)
  status (enum)             certifications[]           created_at
  equipment[]               shift_preferences

staff_schedules ─────────                              scenarios
  PK: schedule_id          optimization_results        PK: scenario_id
  FK: staff_id               PK: result_id             name
  shift_date                 optimization_type          parameters (JSONB)
  shift_type                 input_params (JSONB)       results (JSONB)
  department_id              recommendations (JSONB)    created_by
  is_optimized               cost_impact                created_at
  source (manual/optimizer)  approved_by

audit_logs ──────────────── rag_documents ──────────── chat_sessions
  PK: log_id                 PK: document_id            PK: session_id
  user_id                    title                      user_id
  action                     content_hash               messages (JSONB[])
  resource_type              chunk_count                created_at
  resource_id                last_indexed               metadata
  timestamp                  source_type
  ip_address                                          document_chunks
  details (JSONB)                                       PK: chunk_id
                                                        FK: document_id
                                                        content
                                                        embedding (vector(1024))
                                                        metadata (JSONB)
```

### 5.2 Time-Series Tables (TimescaleDB Hypertables)

```sql
-- metrics_timeseries
time         TIMESTAMPTZ  -- partition key
department_id
metric_name  -- occupancy, wait_time, throughput, ...
value        DOUBLE PRECISION
metadata     JSONB

-- event_stream
time          TIMESTAMPTZ  -- partition key
event_type
source_system
payload       JSONB
processed     BOOLEAN
```

- Automatic partitioning by time (1-day chunks)
- Continuous aggregates for hourly/daily/weekly rollups
- Retention policy: raw data 90 days, hourly aggregates 1 year, daily aggregates 10 years

### 5.3 Vector Store Schema (pgvector)

```sql
CREATE TABLE document_chunks (
    chunk_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID REFERENCES rag_documents(document_id),
    content TEXT NOT NULL,
    embedding vector(1024) NOT NULL,
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX ON document_chunks
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
```

### 5.4 BI Read Replica Views (Power BI)

The BI read replica ([Section 2.7](#27-power-bi-integration-architecture)) does not expose raw operational tables to Power BI. Instead, a dedicated schema of curated views performs de-identification and role scoping before data reaches any BI dataset:

```sql
-- Example: de-identified department scorecard view, no direct patient identifiers
CREATE VIEW bi.department_scorecard AS
SELECT
    d.department_id,
    d.name AS department_name,
    date_trunc('day', e.admission_datetime) AS report_date,
    COUNT(e.encounter_id) AS admissions,
    AVG(EXTRACT(EPOCH FROM (e.discharge_datetime - e.admission_datetime)) / 86400) AS avg_los_days,
    AVG(m.value) FILTER (WHERE m.metric_name = 'occupancy') AS avg_occupancy
FROM encounters e
JOIN departments d ON d.department_id = e.department_id
LEFT JOIN metrics_timeseries m ON m.department_id = d.department_id
GROUP BY d.department_id, d.name, date_trunc('day', e.admission_datetime);

-- Row-level security enforced at the view layer for department-scoped roles
CREATE POLICY dept_scorecard_rls ON bi.department_scorecard
    USING (department_id = current_setting('app.current_department_id')::uuid);
```

- Every BI-facing view lives in a dedicated `bi` schema, kept separate from operational tables, so access grants are auditable at the schema level
- New views require data steward sign-off per [FR-9.7](#fr-97-governance--access-boundary) before being connected to any Power BI dataset

---

## 6. API Specification

### 6.1 REST API Structure

```
/api/v1
├── /auth
│   ├── POST   /login
│   ├── POST   /refresh
│   └── POST   /logout
├── /dashboard
│   ├── GET    /kpis                    (real-time KPI snapshot)
│   ├── GET    /kpis/history            (KPI time-series)
│   └── GET    /departments/{id}/summary
├── /patients
│   ├── GET    /flow                    (patient flow analytics)
│   ├── GET    /flow/bottlenecks        (current bottlenecks)
│   ├── GET    /{id}/journey            (single patient journey)
│   └── GET    /cohort/compare          (cohort comparison)
├── /predictions
│   ├── GET    /admissions/forecast     (admission forecast)
│   ├── GET    /occupancy/forecast      (bed occupancy forecast)
│   ├── GET    /los/{encounter_id}      (LOS prediction)
│   ├── GET    /risk/{encounter_id}     (risk scores)
│   └── GET    /models/performance      (model metrics)
├── /optimization
│   ├── POST   /staffing/optimize       (run staffing optimizer)
│   ├── POST   /beds/optimize           (run bed allocator)
│   ├── POST   /or-schedule/optimize    (run OR scheduler)
│   ├── GET    /results/{id}            (get optimization result)
│   └── POST   /results/{id}/approve    (approve recommendation)
├── /assistant
│   ├── POST   /chat                    (send message, get response)
│   ├── GET    /chat/sessions           (list sessions)
│   ├── GET    /chat/sessions/{id}      (get session history)
│   └── POST   /chat/feedback           (rate response quality)
├── /simulator
│   ├── POST   /scenarios               (create scenario)
│   ├── POST   /scenarios/{id}/run      (run simulation)
│   ├── GET    /scenarios/{id}/results  (get results)
│   └── GET    /scenarios/compare       (compare scenarios)
├── /explainability
│   ├── GET    /predictions/{id}/explain (get SHAP explanation)
│   ├── GET    /models/{id}/importance   (global feature importance)
│   └── GET    /models/{id}/drift        (drift metrics)
├── /twin
│   ├── GET    /state                   (current twin state)
│   ├── GET    /state/historical        (historical state replay)
│   ├── POST   /fork                    (create twin fork)
│   └── GET    /sync/status             (sync status)
├── /documents
│   ├── POST   /upload                  (upload SOP/guideline)
│   ├── GET    /search                  (search documents)
│   └── GET    /{id}                    (get document)
├── /reports
│   ├── GET    /catalog                 (list available Power BI reports for current user)
│   ├── POST   /embed-token             (issue scoped, time-limited Power BI embed token)
│   └── GET    /{report_id}/metadata    (report metadata, last refresh timestamp)
└── /admin
    ├── GET    /audit-logs              (query audit logs)
    ├── GET    /users                   (user management)
    ├── GET    /bi/datasets             (inventory of Power BI datasets/workspaces)
    └── GET    /system/health           (system health)
```

### 6.2 WebSocket Endpoints

```
/ws/v1
├── /dashboard/live      (real-time KPI updates)
├── /alerts/stream       (alert notifications)
├── /twin/state          (digital twin state updates)
└── /assistant/stream    (streaming chat responses)
```

### 6.3 API Standards

- All responses follow the JSON:API specification
- Pagination is cursor-based (not offset-based) for consistency under concurrent writes
- Filtering uses query parameter syntax, e.g. `?filter[department]=ICU&filter[date_gte]=2026-01-01`
- Error responses follow RFC 7807 Problem Details format
- Rate limiting headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`
- API versioning uses a URL path prefix (`/api/v1/`)
- OpenAPI 3.1 specification is auto-generated from FastAPI

---

## 7. ML/AI Pipeline Specifications

### 7.1 Model Registry & Lifecycle

```
Data Collection → Feature Engineering → Training → Evaluation →
Staging → A/B Testing → Production → Monitoring → Retraining
```

**Model Registry Schema:**

| Field | Description |
|---|---|
| model_id | Unique identifier (UUID) |
| model_name | Human-readable name (e.g., `admission_forecast_prophet_v2.4`) |
| model_type | REGRESSION / CLASSIFICATION / TIMESERIES / OPTIMIZATION |
| algorithm | Prophet / LSTM / XGBoost / LightGBM / CatBoost / RandomForest |
| version | Semantic versioning (major.minor.patch) |
| status | DEVELOPMENT / STAGING / PRODUCTION / DEPRECATED / RETIRED |
| training_dataset | Reference to training data snapshot (hash, row count, date range) |
| hyperparameters | JSONB of all training hyperparameters |
| metrics | JSONB of evaluation metrics (MAPE, AUROC, R², etc.) |
| artifact_path | Path to serialized model file in object storage |
| shap_baseline | Precomputed SHAP base values for explanation generation |
| created_at | Training timestamp |
| promoted_at | When moved to production |
| promoted_by | Who approved promotion |

- All models are stored in versioned object storage with immutable snapshots
- Promotion from staging to production requires passing evaluation thresholds, approval from a data analyst or operations manager, and no regression on the holdout test set
- A maximum of 2 production versions run simultaneously (for A/B testing)
- Deprecated models are retained for 1 year for audit and reproducibility purposes

### 7.2 Feature Store

```
Raw Data (PostgreSQL / TimescaleDB)
        │
        ▼
Feature Computation (Pandas + SQLAlchemy)
        │
   ┌────┴────────────────────────────┐
   ▼                                 ▼
Batch Features                  Real-time Features
(daily recalc)                  (event-driven update)
   │                                 │
   ▼                                 ▼
Feature Store (PostgreSQL)      Redis Feature Cache
   │                                 │
   └────────────┬────────────────────┘
                ▼
        ML Inference Service
```

**Core Feature Groups:**

| Feature Group | Features | Update Frequency |
|---|---|---|
| Patient Demographics | age, gender, insurance_type, zip_distance | On admission |
| Clinical | diagnosis_codes[], comorbidity_index, acuity_level, vitals_snapshot, lab_results[] | Every 12h or on new result |
| Encounter History | prior_admissions_12mo, prior_ed_visits_12mo, prior_readmissions, avg_prior_los | On admission (batch lookup) |
| Temporal | hour_of_day, day_of_week, month, is_holiday, is_flu_season, days_since_last_surge | Real-time |
| Operational | dept_occupancy, icu_occupancy, ed_census, staffing_ratio, boarding_count, pending_discharges | Every 5 min |
| Environmental | weather_temp, weather_condition, local_events_flag | Daily batch |

- Feature versioning ensures models can reproduce training-time features at inference time
- Point-in-time correctness: features are computed as of the prediction timestamp, preventing future data leakage
- Feature drift is monitored daily via KL-divergence between training and production distributions per feature

### 7.3 Model Training Specifications

**Model 1: Admission Forecast**

| Parameter | Value |
|---|---|
| Algorithm (Primary) | Prophet with custom regressors |
| Algorithm (Ensemble) | LSTM (2 layers, 128 units, dropout 0.2) |
| Training data | 3+ years historical daily admissions |
| Validation | Rolling 30-day forward validation (walk-forward) |
| Regressors | day_of_week, month, holiday, flu_season, weather, local_events |
| Changepoint prior scale | 0.05 (tuned via Optuna) |
| Forecast horizons | 24h (hourly), 7d (daily), 28d (weekly) |
| Ensemble method | Weighted average, weights optimized on validation MAPE |
| Success threshold | MAPE < 10% (daily), < 15% (hourly) |
| Retraining schedule | Weekly (automated), immediate on drift detection |

**Model 2: Bed Occupancy Prediction**

| Parameter | Value |
|---|---|
| Algorithm | XGBoost Regressor |
| Features | current_census, predicted_admissions, predicted_discharges, scheduled_surgeries, day_of_week, hour, dept_type, historical_occupancy_patterns |
| Target | occupancy_percentage at t+24h, t+48h, t+72h |
| Training split | 70% train / 15% validation / 15% test (temporal split, no shuffle) |
| Hyperparameter tuning | Optuna (100 trials): max_depth [3–10], learning_rate [0.01–0.3], n_estimators [100–1000], subsample [0.6–1.0] |
| Success threshold | MAE < 5 percentage points, R² > 0.80 |
| Retraining | Weekly |

**Model 3: Length of Stay Prediction**

| Parameter | Value |
|---|---|
| Algorithm (Regression) | LightGBM Regressor |
| Algorithm (Classification) | CatBoost Classifier (Short/Medium/Long/Extended) |
| Features | age, gender, diagnosis_codes, comorbidity_index, admission_type, department, vitals, lab_results, insurance, surgical_procedures |
| Categorical handling | CatBoost native categorical encoding; LightGBM with target encoding |
| Class imbalance | SMOTE for minority classes (Extended stay) plus class weights |
| Success threshold | R² > 0.75 (regression), AUROC > 0.85 (classification) |
| Prediction timing | At admission, updated every 12h with new clinical data |
| Retraining | Bi-weekly |

**Model 4: Readmission Risk**

| Parameter | Value |
|---|---|
| Algorithm | Random Forest Classifier |
| Features | LACE+ components (LOS, acuity, comorbidities, ED visits in prior 6mo) plus social determinants, discharge disposition, medication count, follow-up appointment scheduled |
| Target | Binary: readmitted within 30 days (yes/no) |
| Class imbalance | National readmission rate ~15.6% — use class_weight='balanced' plus threshold tuning |
| Success threshold | AUROC > 0.80, precision at 30% recall > 0.50 |
| Retraining | Monthly |

**Model 5: ICU Transfer Risk**

| Parameter | Value |
|---|---|
| Algorithm | CatBoost Classifier |
| Features | vitals_trajectory (last 6 readings), MEWS score, lab_trend (last 3 results), current_diagnosis, age, comorbidity_index, hours_since_admission, current_department |
| Target | Binary: unplanned ICU transfer within 24h |
| Class imbalance | ~3–5% positive rate — focal loss plus oversampling |
| Success threshold | AUROC > 0.85, sensitivity > 0.75 at specificity > 0.80 |
| Prediction frequency | Every 4 hours for admitted patients |
| Retraining | Monthly |

### 7.4 Fine-Tuned LLM Specification

**Base Model:** Mistral Small 4 (24B parameters, Apache 2.0)

**Fine-Tuning Method:** QLoRA

| Parameter | Value |
|---|---|
| Quantization | 4-bit (NF4) |
| LoRA rank | 64 |
| LoRA alpha | 128 |
| LoRA target modules | q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj |
| Learning rate | 2e-4 (cosine schedule with warmup) |
| Batch size | 4 (gradient accumulation 8 → effective batch size 32) |
| Epochs | 3 |
| Max sequence length | 4096 tokens |
| Training framework | Axolotl or Unsloth |
| Hardware | 1x A100 80GB |
| Estimated training time | 8–12 hours |

**Training Dataset Construction:**

| Dataset | Records | Source | Format |
|---|---|---|---|
| Hospital operations Q&A | 5,000 | Expert-curated plus synthetic generation from real operational reports | instruction → response |
| SHAP-to-narrative pairs | 3,000 | Generated from SHAP outputs paired with expert-written explanations | SHAP JSON → narrative text |
| Policy Q&A (RAG grounding) | 2,000 | Hospital SOPs, discharge protocols, staffing guidelines → Q&A extraction | question → policy-grounded answer with citation |
| Scenario analysis dialogues | 1,500 | Expert-crafted what-if conversations with quantitative reasoning | multi-turn dialogue |
| KPI interpretation | 2,000 | Dashboard snapshots → expert commentary on anomalies and trends | metrics JSON → interpretation |
| Root cause analysis | 1,500 | Operational incidents → structured root-cause analysis | situation → root causes → recommendations |
| Refusal examples | 500 | Questions the model should decline (clinical treatment, drug dosing, diagnosis) | question → appropriate refusal plus scope boundary explanation |

**Total: approximately 15,500 training examples**

**Evaluation Benchmarks:**

| Benchmark | Method | Target |
|---|---|---|
| Operations Q&A accuracy | Expert panel scoring (1–5 scale) on 200 held-out questions | Mean score > 4.0 |
| Faithfulness (RAG) | Proportion of claims supported by retrieved context | > 0.90 |
| Hallucination rate | Expert review of 500 responses for unsupported claims | < 5% |
| SHAP narrative quality | Expert comparison: narrative correctly matches SHAP attribution | > 0.95 accuracy |
| Refusal compliance | Model correctly refuses out-of-scope clinical questions | > 0.98 |
| Latency (first token) | Time to first token via vLLM at batch size 1 | < 2s on A10G |

**Model Versioning & Deployment:**

- The fine-tuned adapter is stored in the model registry alongside a reference to the base model
- A/B testing: a new fine-tuned version serves 10% of traffic for 7 days; response quality ratings are compared before promotion
- Rollback: swap the adapter back to the previous version within 60 seconds
- Re-fine-tuning cadence: quarterly, or immediately if evaluation benchmarks drop below threshold

### 7.5 ML Infrastructure

```
┌─────────────────────────────────────────────────────────┐
│                   ML PLATFORM                            │
│                                                          │
│  ┌──────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │ Feature   │  │ Training     │  │ Model Registry    │  │
│  │ Store     │  │ Pipeline     │  │ (MLflow)          │  │
│  │ (PG +     │  │ (Celery +    │  │                   │  │
│  │  Redis)   │  │  GPU worker) │  │ - Versioning       │  │
│  │           │  │              │  │ - Metrics          │  │
│  │ - Batch   │  │ - Optuna     │  │ - Artifacts        │  │
│  │ - Stream  │  │ - Axolotl    │  │ - Lineage          │  │
│  └──────────┘  └──────────────┘  └───────────────────┘  │
│                                                          │
│  ┌──────────────────────┐  ┌──────────────────────────┐  │
│  │ Inference Service     │  │ Monitoring                │  │
│  │ (vLLM + FastAPI)      │  │                           │  │
│  │                       │  │ - Prediction drift (PSI)  │  │
│  │ - Traditional ML      │  │ - Feature drift (KL-div)  │  │
│  │   (scikit/XGB/LGBM)   │  │ - Accuracy decay          │  │
│  │ - LLM (Mistral FT)   │  │ - Latency percentiles     │  │
│  │ - Embedding (BGE)     │  │ - Alert → retrain trigger │  │
│  └──────────────────────┘  └──────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## 8. Testing Strategy & Acceptance Criteria

### 8.1 Testing Layers

| Layer | Scope | Tools | Coverage Target |
|---|---|---|---|
| Unit Tests | Individual functions, utilities, data transformers | pytest (backend), Vitest (frontend) | > 80% line coverage |
| Integration Tests | API endpoints, database operations, service interactions | pytest + httpx (TestClient), Testcontainers (PostgreSQL, Redis) | All API endpoints |
| ML Model Tests | Model training, inference, SHAP explanations | pytest + custom ML test framework | All 5 models + LLM |
| E2E Tests | Full user workflows through the UI | Playwright | Critical paths (Section 8.3) |
| Performance Tests | Load testing, latency verification | Locust / k6 | All NFR-3 targets |
| Security Tests | Penetration testing, auth bypass, injection | OWASP ZAP (automated), annual manual pentest | OWASP Top 10 |
| Accessibility | WCAG 2.1 AA compliance | axe-core plus manual audit | All UI components |
| Chaos Tests | Service failure resilience | Chaos Monkey / LitmusChaos | Database failover, ML service outage, cache failure |

### 8.2 ML-Specific Testing

| Test Category | What It Verifies | Frequency |
|---|---|---|
| Data Validation | Input schema compliance, missing value rates, outlier bounds | Every ingestion batch |
| Training Reproducibility | Same data plus same hyperparameters yields same metrics (±1% tolerance) | Every training run |
| Model Performance Regression | New model version meets or exceeds current production metrics | Before promotion |
| Fairness Testing | Prediction parity across demographic groups (age, gender, insurance); no disparate impact | Every training run |
| SHAP Consistency | SHAP values sum to (prediction − base_value) within tolerance | Every inference batch |
| Adversarial Testing | Model behavior under distributional shift (e.g., pandemic surge, holiday patterns) | Quarterly |
| LLM Guardrail Testing | Refusal of out-of-scope queries, no PHI leakage in responses, citation accuracy | Every fine-tuning run plus weekly sampling |

### 8.3 Critical E2E Test Scenarios

**Scenario 1: Morning Operations Review**
1. Operations manager logs in (MFA) — Dashboard loads in < 2s
2. KPI cards show current-day metrics with real-time updates
3. Click "Admissions Trend" — chart renders with forecast overlay
4. Click ICU occupancy alert — drills into ICU department detail
5. Open AI Assistant — ask "Why is ICU at 93%?" — receive grounded response with contributing factors within 10s
6. Assistant recommends actions — click "Run in Simulator" — scenario executes in < 30s
7. Review simulation results — approve staffing recommendation — logged in audit trail

**Scenario 2: Predictive Alert & Response**
1. System detects predicted ICU occupancy > 90% in 24h
2. Proactive alert pushed to operations manager (in-app plus email)
3. Manager opens alert — views prediction explanation (SHAP waterfall)
4. Clicks "Optimize Staffing" — optimizer runs — recommendations displayed
5. Manager adjusts parameters — re-runs optimizer — approves revised plan
6. Approved schedule pushed to staff scheduling view

**Scenario 3: What-If Scenario Planning**
1. Administrator opens Scenario Simulator
2. Selects template "Flu Season Surge"
3. Adjusts parameters: +30% respiratory admissions, +20% ED volume
4. Runs simulation (1,000 iterations) — results in < 30s
5. Creates second scenario: same surge plus 10 additional nurses
6. Compares both scenarios side-by-side
7. Exports comparison report as PDF with executive summary

**Scenario 4: Digital Twin Incident Replay**
1. Department head opens Digital Twin
2. Sets timeline to last Tuesday 2:00 PM (known surge event)
3. Twin reconstructs hospital state at that timestamp
4. Steps forward in 15-min increments, observing bottleneck formation
5. Forks twin at 1:30 PM — applies hypothetical intervention (3 extra nurses)
6. Runs simulation on forked twin — compares outcome vs. actual

**Scenario 5: Audit & Compliance Review**
1. Compliance officer logs in with auditor role
2. Queries audit log: "All PHI access events for Department X, last 30 days"
3. Filters for anomalous patterns (off-hours access, bulk queries)
4. Drills into specific prediction: views model version, input features, output, explanation
5. Exports audit report as PDF

### 8.4 Acceptance Criteria Summary

| Module | Key Acceptance Criteria |
|---|---|
| Dashboard | All 8 KPIs render correctly with real-time updates; all charts interactive; filters work across all visualizations; < 2s page load |
| Patient Flow | Patient journeys tracked across all stages; bottleneck detection triggers within 5 min of threshold breach; cohort comparison produces statistically valid comparisons |
| Predictive Analytics | All 5 models meet accuracy thresholds (Section 7.3); predictions include SHAP explanations; drift detection alerts fire within 24h of a detected shift |
| Resource Optimization | Staffing optimizer produces feasible schedules respecting all constraints; bed allocator respects isolation and capacity rules; OR scheduler eliminates double-bookings; all solvers complete within time limits |
| AI Assistant | Responses grounded in retrieved context (faithfulness > 0.90); refuses out-of-scope clinical queries; first token < 2s; conversation context maintained across turns |
| Scenario Simulator | Simulations complete in < 30s; results include confidence intervals; scenario comparison renders correctly; templates produce plausible outputs validated against historical data |
| Explainable AI | SHAP explanations generated for every prediction; narratives match feature attributions; model performance dashboard updates daily; audit trail captures every prediction |
| Digital Twin | State syncs within 5 min of the real hospital; historical replay is accurate to event-log data; fork-and-simulate workflow produces results consistent with Module 6; floor plan visualization renders all departments |
| Power BI Reporting | Standalone `.pbix` dashboard opens correctly in Power BI Desktop with a working semantic model and functioning DirectQuery/Import connections; all catalog reports (desktop and embedded) render with correct RLS scoping per role; embedded reports load within the frontend without exposing tenant-wide credentials; DirectQuery visuals reflect data no more than 5 min stale; scheduled distributions deliver on configured cadence; no PHI reaches Power BI without passing through a de-identified/RLS-scoped view |
| Security/Compliance | All HIPAA controls pass audit; MFA enforced; RBAC prevents unauthorized access; audit logs immutable and queryable; PHI encrypted at rest and in transit; Microsoft BAA signed and on file before Module 9 processes production data |

---

## 9. Project Phases & Milestones

| Phase | Duration | Deliverables |
|---|---|---|
| **Phase 1: Foundation** | Weeks 1–4 | Project setup, database schema, FHIR adapter, authentication, data ingestion pipeline, CI/CD |
| **Phase 2: Dashboard & Flow** | Weeks 5–8 | Module 1 (Dashboard with all KPIs and charts), Module 2 (Patient Flow Analytics with bottleneck detection) |
| **Phase 3: Predictive Models** | Weeks 9–14 | Module 3 (all 5 ML models trained, evaluated, deployed), feature store, model registry, Module 7 (SHAP integration) |
| **Phase 4: Optimization** | Weeks 15–18 | Module 4 (staffing, bed allocation, OR scheduling optimizers), integration with predictions |
| **Phase 5: AI & Simulation** | Weeks 19–24 | Fine-tuned LLM, Module 5 (AI Assistant + RAG), Module 6 (Scenario Simulator with DES engine) |
| **Phase 6: Digital Twin** | Weeks 25–28 | Module 8 (Digital Twin with state sync, visualization, fork-and-simulate) |
| **Phase 7: BI Reporting** | Weeks 29–31 | Module 9 (BI read replica + curated views, standalone Power BI Desktop `.pbix` dashboard with its own semantic model, Power BI report catalog, embedded analytics, RLS configuration, Microsoft BAA execution) |
| **Phase 8: Integration & Hardening** | Weeks 32–35 | Cross-module integration, security hardening, HIPAA controls audit, performance testing, penetration testing |
| **Phase 9: UAT & Launch** | Weeks 36–39 | User acceptance testing, compliance review, documentation, training materials, production deployment |

---

## 10. Appendix

### 10.1 Technology Stack Summary

| Layer | Technology |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind CSS, shadcn/ui, React Query |
| Backend | FastAPI, Python, SQLAlchemy |
| Database | PostgreSQL, TimescaleDB extension, pgvector extension |
| Cache/Queue | Redis, Celery |
| Analytics | Pandas, NumPy, Scikit-learn, XGBoost, LightGBM, CatBoost, Prophet |
| Optimization | Google OR-Tools (CP-SAT, MIP, LP) |
| Simulation | SimPy (Discrete Event Simulation) |
| Visualization | Plotly, Apache ECharts |
| BI / Reporting | Power BI Desktop (standalone `.pbix` dashboard), Power BI Service, Power BI Embedded, Power BI REST API, Power BI Gateway (scheduled refresh), Azure AD (service principal for embed tokens) |
| AI/LLM | Fine-tuned Mistral Small 4 (24B), BGE-large-en-v1.5 embeddings, vLLM (production) / Ollama (development), LangGraph, LangChain |
| Fine-tuning | Axolotl or Unsloth, QLoRA |
| Model Registry / Tracking | MLflow |
| Monitoring | Prometheus, Grafana, ELK/Loki, OpenTelemetry |
| Security | Keycloak/Auth0 (OAuth2/OIDC), HashiCorp Vault/AWS KMS |
| Deployment | Docker, Kubernetes, Railway, Vercel, GitHub Actions |

### 10.2 Data Sources for Development & Training

| Dataset | Purpose |
|---|---|
| Healthcare Patient Flow Dataset (9,200+ encounters) | Primary dataset for admissions, wait times, departmental activity, and satisfaction — used for forecasting and operational analytics model development |
| Hospital Operations Dataset | Revenue, LOS, physician performance, occupancy modeling |
| Hospital Bed & Resource Dataset | Staffing, bed, and utilization modeling |

Production deployments replace these development datasets with live FHIR/ADT feeds from the hospital's own EHR system; the datasets above are used for initial model development, validation methodology design, and non-production testing environments.

### 10.3 Resume / Portfolio Impact Summary

This project demonstrates competency across: business analytics, healthcare analytics, decision intelligence, predictive analytics, operations research and optimization, explainable AI, time-series forecasting, full-stack development, applied AI/ML engineering (including LLM fine-tuning), and data visualization.

### 10.4 Open Questions for Future Iteration

- Multi-hospital / multi-tenant architecture if PulseIQ expands to serve hospital networks or health systems rather than a single facility
- Integration testing plan against a live Epic/Cerner sandbox environment prior to first production pilot
- Formal FDA regulatory strategy if any future capability approaches clinical decision-making rather than operational decision-making
- Localization/internationalization if deployed outside U.S. healthcare regulatory contexts (would require re-evaluation of the HIPAA-centric compliance sections against local regulations, e.g., GDPR for EU deployments)

---

*End of document.*
