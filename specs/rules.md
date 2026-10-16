# Engineering Rules & Guardrails Specification
## Task 15: Legal Agreements Agent & Local DocuSign-like Tool

---

## 1. Core Engineering Principles
1. **Deterministic Cryptographic Chain of Custody**:
   - Every contract action (drafting, redlining, signing, execution) must be cryptographically hashed using SHA-256.
   - Any document tampering or manual file edit post-signing must immediately fail verification.
2. **Strict Signatory Authority Enforcement**:
   - Contracts with High or Critical risk ratings, or financial commitments exceeding \$50,000, require C-level or Corporate Counsel approval prior to counterparty signing.
   - Sequential signing order must be strictly preserved when configured: Signer $k$ cannot sign before Signer $k-1$ has executed.
3. **Safe Local File Operations**:
   - All file reads and writes must be protected by canonical path validation preventing path traversal (`../`) attacks.
   - Contract modifications must use atomic file replacement to eliminate race conditions or partial writes.
4. **Offline Autonomy & Cost Efficiency**:
   - Zero reliance on external paid SaaS APIs (DocuSign, Ironclad, OpenAI, Anthropic).
   - All core workflows (drafting, analysis, signing, verification, search) must run 100% locally and deterministically.
   - An optional LLM hook (`claude -p`) is available for discretionary narrative commentary, but is never in the critical path of execution.

---

## 2. Guardrails Architecture

### Guardrail 1: Path Traversal & Sandbox Guard (`src/guardrails/path_guard.py`)
- Restricts all file I/O to the designated workspace directories (`data/agreements`, `data/templates`, `data/audit_vault`).
- Canonicalizes all paths with `Path.resolve()` and verifies that resolved paths reside strictly within the project sandbox.

### Guardrail 2: Cryptographic Tamper & Integrity Guard (`src/guardrails/hash_guard.py`)
- Before any signing step, computes current document hash and matches against stored baseline.
- If document contents have been altered by external processes, aborts immediately with a `TamperDetectedError`.

### Guardrail 3: Signatory Authority & Routing Gate (`src/guardrails/authority_gate.py`)
- Validates that the executing identity matches the expected signer email in the contract roster.
- Rejects out-of-order execution if sequential routing is enforced and prior signers have not executed.
- Verifies financial signing limits (e.g. Director $\le \$25,000$, VP $\le \$100,000$, CEO/CFO unlimited).

### Guardrail 4: Legal Redline Grounding Guard (`src/guardrails/redline_guard.py`)
- Redlines must target existing textual clauses with verified line boundaries.
- Disallows arbitrary deletion of mandatory protective clauses (such as Governing Law, Severability, or Mutual Confidentiality).

---

## 3. Error Handling & Status Codes
- All errors must raise explicit domain exceptions:
  - `ContractNotFoundError`: Specified contract ID does not exist.
  - `SignatoryUnauthorizedError`: User attempting to sign is not authorized or out of sequence.
  - `TamperDetectedError`: SHA-256 document fingerprint does not match audit vault records.
  - `InvalidStateTransitionError`: Attempting to sign an expired or draft agreement that has not completed review.
