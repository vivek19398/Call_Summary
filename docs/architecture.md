# Privacy-First Call Analytics Architecture

## Pipeline

```mermaid
flowchart LR
    A[Transcript input] --> B[Raw layer]
    A --> C[AI data processor]
    C --> D[Deterministic PII detection]
    D --> E[HMAC pseudonymisation]
    E --> F[Refined tables]
    F --> G[AI content analyzer]
    F --> H[AI summarizer]
    G --> I[Findings and agent metrics]
    H --> J[Safe call summary]
    J --> Q[LLM summary evaluator]
    O[Human-reviewed examples] --> Q
    Q --> R[Weighted scores and verdict]
    F --> N[Transcript Q&A]
    O[Human-reviewed examples] --> N
    N --> P[Input/output guardrails]
    D --> K[Encrypted PII mapping]
    L[Product owner RBAC] --> K
    L --> M[Access audit]
```

The AI data processor sees the original transcript because it must identify
relationships and exact entities. The content analyzer and summarizer receive
only refined, pseudonymised data. Once refinement completes, analysis and
summarisation run in parallel because they are independent.

## Data Layers

### Raw

`raw/calls`

- Immutable encrypted transcript versions keyed by `raw_record_id`
- Stable `call_id`, source name, ingestion timestamp, and SHA-256 content hash
- Restricted to ingestion/reprocessing workloads

### Refined

`refined/call_details`

- Direction, timestamps, duration in seconds, and language

`refined/participant_details`

- Stable HMAC participant IDs for longitudinal agent/customer metrics
- Role, claim relationship, pseudonymous organization, and agent indicator

`refined/topics`

- Topic, subtopic, sentiment, and outcome

`refined/content`

- Utterance-level redacted content
- Pseudonymous speaker ID, sequence, timestamp, and PII-token count

### Analysis

`analysis/findings`

- PII presence, conduct, vulnerability, compliance, and process risks
- Severity, redacted evidence, and recommended action

`analysis/agent_performance`

- Empathy, clarity, compliance, and resolution scores
- Strengths and coaching opportunities

`analysis/summary_evaluations`

- Generation model, evaluator model, and evaluation profile
- Groundedness, caller, facts, actions, completeness, professionalism, format,
  and privacy scores
- Deterministically weighted overall score and good/okay/bad verdict
- Issues, strengths, and recommended improvements

### Summary

`summary/call_summaries`

- Validated summary of refined data
- Maximum 1,500 characters

### Restricted

`restricted/pii_mapping`

- Pseudonym token and HMAC hash
- Actual value encrypted with Fernet
- Files are created with owner-only permissions

`restricted/access_audit`

- Product-owner access event, actor ID, timestamp, call ID, and record count

## Privacy Controls

- Data minimisation: analytics receives tokens instead of clear identifiers.
- Separation of duties: re-identification uses a separate access key and API.
- Encryption: mapping values are encrypted independently of pseudonym hashes.
- Stable pseudonyms: keyed HMAC enables cross-call metrics without exposing PII.
- Auditability: successful mapping access is recorded.
- No secret logging: credentials and decrypted values are not logged.
- Idempotence: refined and analytics records upsert by stable business keys.
- Write safety: CSV/Parquet snapshots use atomic replacement and a
  cross-process file lock.
- Verification-aware QA: routine collection or confirmation of identity and
  contact details for legitimate claim verification is not treated as a
  compliance failure. Findings require an additional risk signal.

## Production Deployment Requirements

The local filesystem implementation demonstrates the contracts. A production
deployment should replace it with:

- Object storage for raw transcripts with customer-managed encryption keys
- A governed warehouse/lakehouse for refined and analysis tables
- A dedicated secrets manager for all keys
- SSO and role-based access rather than a shared HTTP header
- Network isolation and private model endpoints where required
- Retention and deletion policies by jurisdiction and insurance product
- Data-loss-prevention scanning and model/vendor data-processing agreements
- Central audit logs, alerting, tracing, and model-quality monitoring

Raw and identity data must never be used for general analyst access. Legal,
security, and data-protection teams should approve retention periods and the
lawful basis for each use case before production launch.

## Transcript Q&A Guardrails

The Q&A assistant is scoped to one processed call and receives refined,
pseudonymised records only. Redacted good examples and reviewer feedback from
okay/bad examples are retrieved as response-quality guidance; the prompt
forbids treating them as facts about the current call.

Deterministic controls reject prompt-injection, hidden-prompt disclosure,
token reversal, re-identification, and cross-call requests before an AI call.
Known call identities and common PII typed into a question are pseudonymised.
The answer is scanned again for common PII patterns before it is returned.

## Model Selection and LLM Evaluation

Generation and evaluation models are selected independently from an approved
OpenRouter catalog while sharing the same configured API key. The evaluator
receives only the pseudonymised call, generated summary, evaluation profile,
and redacted human-reviewed examples.

The LLM supplies criterion scores and evidence-based reasons. Application code
then clamps scores, applies profile weights, enforces the deterministic summary
validation result, and assigns the final verdict. This prevents the evaluator
from controlling its own aggregate result and allows fair comparison across
model combinations in CRM analytics and SQL.
