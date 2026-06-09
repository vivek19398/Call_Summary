# Brightbeam Privacy-First Call Analytics

A layered Flask application that processes insurance call transcripts into
pseudonymised analytics tables, compliance and quality findings, and a
validated operational summary.

## Five-Minute Overview

Brightbeam is a privacy-first insurance call intelligence platform. It turns
call transcripts into structured CRM data, pseudonymised analytics, compliance
findings, agent-performance insights, action items, and an operational summary.
An independent LLM evaluator checks each generated summary before it is trusted.

### End-to-End Flow

```mermaid
flowchart LR
    A["Call transcript"] --> B["Raw layer<br/>Encrypted original retained"]
    B --> C["AI data processor"]
    C --> D["PII detection and tokenisation"]
    C --> E["Structured data extraction"]

    D --> F["Refined PII-safe content"]
    E --> G["Customer and agent details"]
    E --> H["Topics"]
    E --> I["Content records"]

    F --> J["AI content analyzer"]
    G --> J
    H --> J
    I --> J

    J --> K["Compliance and risk findings"]
    J --> L["Agent-performance metrics"]
    J --> M["Action items"]
    J --> N["Generated summary"]

    F --> O["Independent LLM evaluator"]
    K --> O
    M --> O
    N --> O

    O --> P["Groundedness, accuracy,<br/>completeness and privacy scores"]
    P --> Q["Model comparison dashboard"]

    K --> R["CRM analytics"]
    L --> R
    M --> R
    G --> S["Restricted product-owner view"]
    P --> T["SQL workbench"]
    R --> T

    F --> U["Transcript Q&A"]
    U --> V["PII and prompt-injection guardrails"]
```

### Core Components

| Component | Responsibility |
| --- | --- |
| Raw data layer | Retains the encrypted original transcript for audit and controlled reprocessing. |
| AI data processor | Extracts participants, topics, call metadata, content, and PII entities. |
| Privacy service | Replaces sensitive values with stable HMAC tokens and encrypts the restricted mapping. |
| Refined data layer | Stores customer/agent details, topics, and PII-safe content for analytics. |
| AI content analyzer | Detects compliance concerns, vulnerabilities, conduct issues, and coaching opportunities. |
| Summary generator | Produces the operational summary and supported action items. |
| Independent LLM evaluator | Checks the summary against the refined transcript and structured findings. |
| CRM dashboard | Shows call duration, topic demand, resolution, risk, and agent performance. |
| Product-owner view | Allows authorised users to resolve pseudonymous values to actual data. |
| SQL workbench | Provides an Athena-style interface for querying the generated tables. |
| Transcript assistant | Answers questions about one call with PII and prompt-injection guardrails. |

### Five-Minute Talk Track

1. **The problem:** insurance calls contain valuable CRM information and
   sensitive personal, claim, health, and financial data. Manual review is slow
   and inconsistent.
2. **Processing and privacy:** the original call is retained in a restricted
   raw layer. AI extracts structured information, while deterministic services
   replace PII before data enters the analytics layer.
3. **Analysis:** the content analyzer identifies topics, outcomes, compliance
   risks, vulnerabilities, agent strengths, coaching opportunities, and
   follow-up actions. Legitimate identity-verification questions are evaluated
   in context rather than automatically classified as violations.
4. **LLM evaluation:** a separately selectable model compares the generated
   summary with the refined source records. It checks whether the output is
   factual, complete, correctly attributed, actionable, and privacy-safe.
5. **Business value:** agents receive summaries and actions, managers receive
   CRM and performance analytics, product owners receive controlled identity
   access, and analysts can query governed tables through the SQL workbench.

PII replacement, hashing, encryption, storage, verdict calculation, and access
control are application responsibilities, not LLM responsibilities. See
[docs/architecture.md](docs/architecture.md) for the full design.

## Output Tables

Every table is exported to both CSV and Parquet under `DATA_ROOT`:

```text
data/
  raw/calls.*
  refined/call_details.*
  refined/participant_details.*
  refined/topics.*
  refined/content.*
  analysis/findings.*
  analysis/agent_performance.*
  summary/call_summaries.*
  restricted/pii_mapping.*
  restricted/access_audit.*
```

Raw transcripts and mapping values are encrypted at rest. Refined content uses
stable HMAC tokens such as `[CUSTOMER_...]`, `[NAME_...]`, and
`[CLAIM_REFERENCE_...]`. This supports aggregate CRM metrics without exposing
clear identities to analysts.

## Setup

Requires Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

For local development, configure at minimum:

```dotenv
OPENROUTER_API_KEY=sk-or-v1-your-key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openai/gpt-5.4
OPENROUTER_EVALUATOR_MODEL=google/gemini-2.5-flash
```

For production, set `APP_ENV=production` and configure independent strong
values for `SECRET_KEY`, `PII_HASH_KEY`, `PII_ENCRYPTION_KEY`, and
`PRODUCT_OWNER_ACCESS_KEY`. The application refuses to start if these values
are missing.

Generate a Fernet encryption key with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Run

Development:

```bash
flask --app main run --debug
```

Production-style local process:

```bash
gunicorn --workers 2 --bind 0.0.0.0:8000 main:app
```

Health check:

```bash
curl http://127.0.0.1:5000/health
```

## Restricted Product-Owner View

For the local demo, open:

```text
http://127.0.0.1:5000/product-owner?key=abc
```

After processing a call, the main UI also displays a direct parameterized link:

```text
http://127.0.0.1:5000/product-owner?key=abc&call_id=CALL_ID
```

The page shows the summary, participants, topics, findings, agent metrics,
redacted content, and decrypted PII mapping. Query-string access is disabled
automatically when `APP_ENV=production`.

CRM analytics dashboard:

```text
http://127.0.0.1:5000/crm-analytics?key=abc
```

It reports call volume and duration, topic demand, resolution rate, agent
leaderboards, strengths, coaching opportunities, concerns, and call-level
drill-down.

## Model Selection and LLM Evaluation

The processor UI uses one OpenRouter API key while allowing independent model
selection for summary generation and evaluation. The approved demo catalog
uses exact OpenRouter model IDs:

- `openai/gpt-5.4`
- `anthropic/claude-sonnet-4.6`
- `google/gemini-2.5-flash`

Check model performance at:

`http://127.0.0.1:5000/crm-analytics?key=abc#model-performance`

The dashboard compares generation model, evaluator model, evaluation profile,
average score, verdict distribution, and run count. Individual evaluation
records are also available in the SQL workbench as
`analysis_summary_evaluations`.

Historical records created with `~openai/gpt-latest` retain that alias for
audit accuracy. OpenRouter may have resolved the alias to different models over
time, so those old records cannot be safely relabelled with an exact model ID.

Evaluation profiles change deterministic criterion weights:

- **Balanced** for general CRM handoff quality
- **Claims accuracy** for caller, facts, and action correctness
- **Compliance and privacy** for privacy-safe and policy-compliant output

The evaluator scores groundedness, caller accuracy, critical facts, action
accuracy, completeness, professionalism, format compliance, and privacy. The
application calculates the weighted overall score and good/okay/bad verdict
itself rather than trusting the model's aggregate score. Every run is stored in
`analysis/summary_evaluations` with its generator, evaluator, profile, scores,
issues, and recommendations. CRM analytics and the SQL workbench can compare
model combinations over repeated runs.

### Why LLM Evaluation Is Required

A summary can be fluent and convincing while still inventing information,
misattributing a statement, omitting a vulnerability, exposing PII, or creating
an unsupported action. The evaluator acts as an independent quality gate rather
than accepting the generator's self-assessment.

Generation and evaluation models can be selected independently. This supports
comparisons such as GPT-5.4 generating a summary while Gemini evaluates it, or
Claude generating while GPT-5.4 evaluates. Cross-model evaluation helps reduce
self-assessment bias and exposes differences between model combinations.

| Metric | Why it matters in insurance calls |
| --- | --- |
| Groundedness | Detects claims that are not supported by the transcript or structured records. |
| Caller accuracy | Ensures customer and agent statements are attributed to the correct speaker. |
| Critical facts | Checks claim status, amounts, dates, commitments, contact details, and other material facts. |
| Action accuracy | Confirms action items are supported, correctly assigned, and operationally useful. |
| Completeness | Detects omitted outcomes, risks, vulnerabilities, promises, or required follow-ups. |
| Privacy | Prevents raw PII or improperly resolved pseudonymous values from appearing in the summary. |
| Professionalism | Measures clarity, neutrality, and suitability for a CRM or regulated workflow. |
| Format compliance | Confirms that the output follows the required summary and action-item structure. |

The result includes criterion scores, a weighted overall score, a
`good`/`okay`/`bad` verdict, identified issues, and recommendations. These
records make model selection measurable and auditable instead of relying on
subjective impressions from a few summaries.

## Transcript Q&A

After a call is processed, a transcript assistant appears below the result.
It answers questions using only that call's pseudonymised refined records.
The human-reviewed `good`, `okay`, and `bad` examples provide in-context
quality guidance, but are explicitly excluded as factual sources.

The chat path applies deterministic controls before and after the model call:

- prompt-injection and cross-call requests are rejected;
- known call PII and common identifiers in questions are tokenised;
- the model never receives raw transcripts or the restricted identity mapping;
- answers must be grounded in the current call or state that the information
  is unavailable;
- detected PII in model output is redacted before returning to the browser.

The protected JSON endpoint remains available:

```bash
curl \
  -H "X-Product-Owner-Key: $PRODUCT_OWNER_ACCESS_KEY" \
  -H "X-Product-Owner-Id: product-owner-id" \
  http://127.0.0.1:5000/api/calls/CALL_ID/pii-mapping
```

Successful access is written to `restricted/access_audit`. A real deployment
should replace the shared header with SSO and role-based authorization.

## Test

Tests use fake AI stages and do not make paid API calls:

```bash
pytest
```

Coverage includes parsing, pseudonymisation, encryption, CSV/Parquet upserts,
raw/refined separation, analyzer input privacy, endpoint authorization, and
production configuration checks.

## Important Production Notes

Sending full transcripts to an external model provider requires an approved
data-processing agreement, appropriate retention settings, and a documented
lawful basis. For higher-sensitivity workloads, use a private deployment or
provider configuration that guarantees no training and controlled retention.

Filesystem storage demonstrates the data contracts. Production should use
encrypted object storage and a governed warehouse/lakehouse with retention,
deletion, lineage, monitoring, and jurisdiction-specific access policies.
