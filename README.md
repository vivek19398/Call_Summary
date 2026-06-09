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

## Local Installation and Run Guide

### 1. Prerequisites

Install the following before cloning the project:

- Git
- Python 3.11 or newer
- An OpenRouter account and API key

Confirm that Git and Python are available:

```bash
git --version
python3 --version
```

On Windows, use `python --version` if `python3` is not available.

### 2. Clone the Repository

```bash
git clone https://github.com/vivek19398/Call_Summary.git
cd Call_Summary
```

### 3. Create a Virtual Environment

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Windows Command Prompt:

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

The terminal prompt should show `(.venv)` after activation.

### 4. Install the Python Libraries

Upgrade `pip`, then install the declared project requirements:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The main libraries include Flask, OpenAI/OpenRouter clients, LangChain
integrations, pandas, PyArrow, cryptography, pytest, and Gunicorn.

As an alternative, developers with `uv` installed can create the application
environment from `pyproject.toml` and install the test runner with:

```bash
uv sync
uv pip install pytest
```

### 5. Create the Environment File

Copy the provided example:

macOS or Linux:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Open `.env` and replace the API-key placeholder:

```dotenv
APP_ENV=development
OPENROUTER_API_KEY=sk-or-v1-your-real-key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openai/gpt-5.4
OPENROUTER_EVALUATOR_MODEL=google/gemini-2.5-flash
SECRET_KEY=local-development-secret
PII_HASH_KEY=local-development-hash-secret
PII_ENCRYPTION_KEY=local-development-encryption-secret
PRODUCT_OWNER_ACCESS_KEY=abc
DATA_ROOT=data
```

Only `OPENROUTER_API_KEY` must be replaced to run the local demo. Never commit
the `.env` file; it is excluded by `.gitignore`.

The generation and evaluation models use the same OpenRouter API key. The UI
allows each model to be selected independently.

### 6. Start the Flask Application

Make sure the virtual environment is active, then run:

```bash
flask --app main run --debug
```

The terminal should report that the application is available at:

```text
http://127.0.0.1:5000
```

Open that address in a browser. Keep the terminal running while using the
application. Stop the server with `Ctrl+C`.

If the `flask` command is not found, use:

```bash
python -m flask --app main run --debug
```

### 7. Process the First Call

1. Open `http://127.0.0.1:5000`.
2. Select one of the bundled sample transcripts or paste a transcript.
3. Choose the summary-generation model.
4. Choose a separate evaluation model and evaluation profile.
5. Select **Process call**.
6. Review the summary, action items, findings, and LLM evaluation scores.

The first processed call creates the local `data/` directory and writes the
raw, refined, analysis, summary, and restricted CSV/Parquet tables. The
repository includes pseudonymised demo files from the refined, analysis, and
summary layers. Raw transcripts, restricted PII mappings, access-audit records,
and runtime lock files remain excluded from Git.

### 8. Open the Demo Views

| View | Local URL |
| --- | --- |
| Call processor | `http://127.0.0.1:5000/` |
| Product-owner view | `http://127.0.0.1:5000/product-owner?key=abc` |
| CRM analytics | `http://127.0.0.1:5000/crm-analytics?key=abc` |
| Model performance | `http://127.0.0.1:5000/crm-analytics?key=abc#model-performance` |
| SQL workbench | `http://127.0.0.1:5000/sql-workbench?key=abc` |
| Health check | `http://127.0.0.1:5000/health` |

The query-string key is enabled only for the local demonstration. Production
mode disables this access pattern.

### 9. Verify the Installation

Check the health endpoint:

```bash
curl http://127.0.0.1:5000/health
```

Run the automated test suite in a second terminal with the virtual environment
active:

```bash
pytest -q
```

Tests use fake AI stages and do not consume OpenRouter credits.

### 10. Production-Style Local Run

For a production-style process on macOS or Linux:

```bash
gunicorn --workers 2 --bind 0.0.0.0:8000 main:app
```

Then open `http://127.0.0.1:8000`.

Before using `APP_ENV=production`, configure independent strong values for
`SECRET_KEY`, `PII_HASH_KEY`, `PII_ENCRYPTION_KEY`, and
`PRODUCT_OWNER_ACCESS_KEY`. The application refuses to start in production if
these values are missing.

Generate a Fernet encryption key with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### Common Setup Problems

| Problem | Resolution |
| --- | --- |
| `OPENROUTER_API_KEY is not configured` | Add a valid key to `.env`, then restart Flask. |
| AI request returns `401` | Confirm the OpenRouter key is valid and has no extra quotes or spaces. |
| `flask: command not found` | Activate `.venv` and run `python -m pip install -r requirements.txt`. |
| `No module named ...` | Confirm the virtual environment is active and reinstall the requirements. |
| Parquet/PyArrow installation fails | Upgrade `pip` and use a supported 64-bit Python 3.11+ installation. |
| Port 5000 is already in use | Run `flask --app main run --debug --port 5001`. |
| Product-owner link returns unauthorized | Use the value configured in `PRODUCT_OWNER_ACCESS_KEY`. |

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
