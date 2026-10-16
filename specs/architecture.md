# System Architecture Specification
## Task 15: Legal Agreements Agent & Local DocuSign-like Tool

---

## 1. High-Level Architecture

The Legal Agreements Agent couples a deterministic cryptographic signing and contract lifecycle engine with an intelligent agentic reasoning layer for clause analysis, risk assessment, redlining, and obligation tracking.

```mermaid
flowchart TD
    subgraph Ingestion["1. Ingestion & Template Layer"]
        Templates[Standard Legal Templates] --> TemplateEngine[Template Engine]
        Counterparty[Counterparty Raw Contracts] --> IngestionEngine[Contract Ingestion]
        TemplateEngine & IngestionEngine --> Agreement[(Agreement Document & Metadata)]
    end

    subgraph Reasoning["2. Agentic Reasoning & Analysis Layer"]
        Agreement --> ClauseExtractor[Clause Extractor]
        ClauseExtractor --> RiskAnalyzer[Risk Assessment Engine]
        RiskAnalyzer --> RedlineGen[Surgical Redline Generator]
        RedlineGen --> AnalysisReport[(Contract Risk & Redline Report)]
    end

    subgraph Signing["3. Local DocuSign-like Signing Layer"]
        Agreement --> AuthorityGate{Authority & Routing Gate}
        AuthorityGate -->|Approved| HashEngine[SHA-256 Chain of Custody]
        HashEngine --> SignerEngine[Digital Signature Stamper]
        SignerEngine --> AuditVault[(Immutable Audit Trail & Certificate)]
        SignerEngine --> ExecutedDoc[(Signed Executed Agreement)]
    end

    subgraph Discovery["4. Search & Obligation Discovery"]
        ExecutedDoc --> ContractIndexer[Contract Indexer]
        ContractIndexer --> ObligationEngine[Obligation & Query Agent]
        ObligationEngine --> TerminalUI[Interactive CLI & Reports]
    end
```

---

## 2. Core Subsystems

### 2.1 Agreement & Template Lifecycle Engine (`src/engine/`)
- Manages agreement lifecycle transitions:
  $$\text{DRAFT} \longrightarrow \text{IN\_REVIEW} \longrightarrow \text{PENDING\_SIGNATURES} \longrightarrow \text{PARTIALLY\_SIGNED} \longrightarrow \text{EXECUTED}$$
- Provides templating parameter replacement (parties, effective date, jurisdiction, liability multiple, fee schedule).
- Enforces YAML frontmatter specification containing contract metadata, signer rosters, and state flags.

### 2.2 Local DocuSign Signing & Audit Engine (`src/signing/`)
- **Digital Signature Stamper**:
  - Validates signer authorization against designated email and role.
  - Generates a cryptographically anchored signature block containing signer name, title, timestamp (UTC ISO-8601), session token, and SHA-256 fingerprint.
- **Audit Trail & Certificate of Completion**:
  - Calculates cumulative hash: $H_n = \text{SHA256}(H_{n-1} + \text{SignerPayload}_n)$.
  - Produces an official tamper-evident Certificate of Completion recording all parties, signing sequence, document fingerprints, and audit event logs.
- **Tamper Detection**:
  - Verifies stored document content against recorded hash chain. If any text is altered outside the signing workflow, verification immediately fails with error alert.

### 2.3 Clause Extraction & Risk Analysis Engine (`src/analysis/`)
- **Clause Extractor**:
  - Uses semantic patterns and regex heuristics to extract standard contractual clauses:
    - Limitation of Liability
    - Indemnification & Defense
    - Confidentiality & Non-Disclosure
    - Term, Renewal & Termination for Convenience
    - Governing Law & Jurisdiction
    - Restrictive Covenants (Non-Compete, Non-Solicit)
- **Risk Analyzer**:
  - Evaluates clause favorability against corporate playbook guidelines.
  - Flags high-risk conditions: uncapped liabilities, one-sided indemnification, short termination notice ($<30$ days), broad non-competes.
  - Computes agreement risk grade: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- **Redline Generator**:
  - Produces surgical line-by-line redlines modifying problematic language into standard corporate terms.

### 2.4 Obligation & Discovery Agent (`src/discovery/`)
- **Contract Indexer**:
  - Inverted term index across all agreement bodies, metadata, and extracted clauses.
- **Obligation Query Agent**:
  - Answers key business questions:
    - "Which agreements have uncapped liability?"
    - "What contracts expire within the next 90 days?"
    - "What is our payment commitment to Vendor X?"
  - Returns grounded citations with document ID, line numbers, and exact clause text.

---

## 3. Data Directory Layout
```
data/
├── templates/
│   ├── nda_mutual.md
│   ├── msa_standard.md
│   ├── sow_professional_services.md
│   ├── offer_letter_employment.md
│   └── saas_vendor_agreement.md
├── agreements/
│   ├── drafts/
│   ├── in_review/
│   └── executed/
└── audit_vault/
    └── certificates/
```
