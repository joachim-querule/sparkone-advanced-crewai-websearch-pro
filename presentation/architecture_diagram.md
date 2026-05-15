# Diagramme d'architecture

```mermaid
flowchart TD
    A[client_brief_full.json] --> B[Brief Intelligence Crew]
    B --> B1[Brief Intake Analyst]
    B --> B2[Client Context Synthesizer]
    B --> B3[SparkMemory Builder]
    B --> C{Score brief}
    C -->|< 50| D[NEEDS_MORE_INFORMATION]
    C -->|50-75| E[Strategy with assumptions]
    C -->|> 75| F[Normal strategy launch]
    E --> G[Marketing Strategy Crew]
    F --> G
    G --> G1[Market Analyst]
    G --> G2[SEO Strategist]
    G --> G3[Copywriter]
    G --> G4[Social Planner]
    G --> H[Business Viability Crew]
    H --> H1[Business Model Analyst]
    H --> H2[Offer Maturity Analyst]
    G --> I[Project Manager Consolidation]
    H --> I
    I --> J[Validation & Quality Crew]
    J --> J1[Brand Guardian QA]
    J --> J2[Feasibility Checker]
    J --> J3[Human Validation Preparer]
    J --> K[Outputs JSON + Markdown]
    K --> L[Human Validation Room]
```
