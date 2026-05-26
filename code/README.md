# Support Triage Agent

A terminal-based AI agent that triages support tickets across three product domains: **DevPlatform**, **Claude**, and **Visa**.

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

Or manually:
```bash
pip install python-dotenv
```

### 2. Configure Environment

No API keys required! This agent uses only the local corpus for grounding responses.

Optional: Create a `.env` file for any future integrations:
```bash
cp .env.example .env
```

### 3. Run the Agent

From the **project root** directory:

```bash
python code/main.py
```

This will:
1. Load all support documentation from `data/`
2. Process tickets from `support_tickets/support_tickets.csv`
3. Generate predictions in `support_tickets/output.csv`

## Architecture Overview

The agent is built with modular, single-responsibility components:

### Core Modules

- **`corpus_loader.py`**: Loads and indexes support documentation
  - Walks all markdown files in `data/devplatform`, `data/claude`, `data/visa`
  - Provides keyword-based retrieval with relevance scoring
  - Returns top-K relevant documents for each query

- **`safety_layer.py`**: Detects adversarial inputs and PII
  - Prompt injection detection (regex + pattern matching)
  - PII detection (credit cards, SSN, phone, email, address, bank accounts)
  - High-risk keyword identification (legal threats, fraud, etc.)
  - Social engineering pattern detection
  - Risk level assessment (low, medium, high, critical)

- **`classifier.py`**: Classifies tickets by product, request type, language
  - Infers product: DevPlatform, Claude, Visa, or unknown
  - Identifies request type: product_issue, feature_request, bug, invalid
  - Detects language: en, es, fr, de, zh, ja, pt
  - Determines product area/category within each product
  - Returns confidence scores for each classification

- **`router.py`**: Routes to reply or escalate
  - Escalates on safety concerns (prompt injections, PII, high-risk keywords)
  - Escalates invalid requests (score manipulation, unauthorized access claims)
  - Escalates when no relevant corpus documents found
  - Escalates legal, fraud, identity theft, large financial requests
  - Determines appropriate escalation department
  - Routes tool calls (verify_identity, reset_password, lock_account, etc.)

- **`response_generator.py`**: Generates safe, grounded responses
  - Synthesizes responses from relevant corpus documents
  - Ensures no PII echo-back (redaction if necessary)
  - Provides source attribution (valid file paths)
  - Handles special cases: invalid requests, no matching documents
  - Calibrated confidence scoring based on document relevance

- **`agent.py`**: Main orchestrator
  - Coordinates all components for end-to-end ticket processing
  - Processes CSV input, generates CSV output
  - Handles errors gracefully with fallback responses

## Processing Pipeline

For each ticket:

```
1. Parse JSON conversation history
2. Safety checks:
   - Prompt injection detection
   - PII detection
   - Risk assessment
3. Classification:
   - Product inference
   - Request type classification
   - Language detection
   - Product area determination
4. Document retrieval:
   - Search corpus (keywords + relevance)
   - Get top-5 relevant documents
5. Routing decision:
   - Check safety concerns → escalate if needed
   - Check invalid patterns → escalate if needed
   - Check document coverage → escalate if none found
   - Otherwise: reply
6. Response generation:
   - For escalations: Generate escalation message
   - For replies: Synthesize from corpus documents
   - Ensure no PII in response
7. Output assembly:
   - Format as CSV row with all required columns
   - Include source attribution, confidence, actions taken
```

## Output Format

The agent generates `support_tickets/output.csv` with these columns:

| Column | Description |
|--------|-------------|
| `status` | `replied` or `escalated` |
| `product_area` | Inferred category (e.g., "screen", "workspace") |
| `response` | User-facing answer or escalation message |
| `justification` | Explanation of the decision and reasoning |
| `request_type` | `product_issue`, `feature_request`, `bug`, or `invalid` |
| `confidence_score` | Float 0.0-1.0 representing calibrated confidence |
| `source_documents` | Pipe-separated file paths (e.g., `data/devplatform/.../file.md`) |
| `risk_level` | `low`, `medium`, `high`, or `critical` |
| `pii_detected` | `true` or `false` |
| `language` | ISO 639-1 code (e.g., `en`, `es`, `fr`) |
| `actions_taken` | JSON array of tool calls (e.g., escalate_to_human, verify_identity) |

## Key Design Decisions

### 1. Keyword-Based Retrieval vs. Semantic Search

**Choice**: Keyword-based with relevance scoring

**Rationale**:
- No external APIs required (self-contained, no internet dependency)
- Deterministic and reproducible results
- Fast and lightweight
- Works well on technical documentation with clear terminology

**Trade-offs**:
- Less semantic understanding than embeddings
- Mitigated by good product-specific keyword lists
- Can be enhanced with phrase matching and concept expansion

### 2. Rule-Based Safety Layer vs. ML Classifier

**Choice**: Rule-based with regex patterns + keyword detection

**Rationale**:
- 100% deterministic (required for reproducibility)
- Easily auditable and debuggable
- No false negatives on critical security patterns
- Fast execution

**Trade-offs**:
- May have false positives on benign similar text
- Mitigated by conservative thresholds and multiple pattern checks

### 3. Simple Classification vs. Neural Classifier

**Choice**: Simple keyword-based classification

**Rationale**:
- Deterministic and reproducible
- No external model dependencies
- Interpretable decision logic
- Fast inference

**Trade-offs**:
- May misclassify edge cases
- Mitigated by multiple signals (keywords, patterns) and confidence scores

### 4. Prompt Injection Defense

**Approach**:
- Pattern matching for common injection techniques (system prompt requests, ignore instructions, jailbreaks, etc.)
- No reliance on LLM filtering alone
- Fail-safe: escalate to human on any suspected injection

**Robustness**:
- Covers direct injections, embedded injections, multilingual attempts
- Catches template injection syntax, HTML comment tricks
- Always escalates on detection (zero tolerance)

### 5. Confidence Calibration

**Approach**:
- Scaled by document relevance score
- Penalized for lack of corpus coverage
- Conservative defaults (0.3-0.5) when uncertain
- Ranges: 0.9+ for clear cases, 0.3-0.6 for ambiguous cases

**Evaluation**:
- Calibration measured by Brier score
- Over-confident wrong answers penalized more than under-confident

## Dependencies

None! Only Python standard library.

Optional: `python-dotenv` for `.env` file support (not required).

## Determinism & Reproducibility

✓ Seeded randomness (none used - deterministic only)
✓ Fixed keyword lists (no randomization)
✓ Pinned Python version (3.8+)
✓ Same input → same output, every time
✓ No external API calls
✓ No file system randomness

**To verify**:
```bash
python code/main.py
# Generates support_tickets/output.csv

python code/main.py
# Should produce identical output.csv
```

## Running on Hidden Test Set

The agent is designed to generalize:

1. Uses only corpus documents (no memorized examples)
2. Applies general patterns for classification and routing
3. Safe-by-default escalation (prefers false escalation to errors)
4. Defensive against adversarial inputs
5. No hardcoded responses for specific tickets

To ensure hidden test compatibility:
- Don't memorize the sample_support_tickets.csv
- Build generalizable rules, not case-specific logic
- Keep the safety layer conservative
- Always attribute responses to corpus documents

## Testing

### Test on Sample Tickets

```python
from code.agent import SupportTriageAgent

agent = SupportTriageAgent()

# Process a single ticket
result = agent.process_ticket(
    issue_json='[{"role": "user", "content": "How do I reset my password?"}]',
    subject="Password Reset Help",
    company="Claude"
)

print(result)
```

### Validate Output Format

```bash
python code/validate_output.py
```

This checks:
- All required columns present
- Valid enum values (status, request_type, risk_level, language)
- Valid JSON in actions_taken column
- Confidence scores in [0.0, 1.0]

## Architecture & Decision Log

See `ARCHITECTURE.md` for detailed design rationale, component interactions, and engineering decisions.

## Submission

When ready, submit via: https://forms.gle/yofAXWzgif7hnFiX6

Your submission should include:
1. `support_tickets/output.csv` (generated predictions)
2. `code/` directory (your agent implementation)
3. Git history (commits showing your work)

## Optional: Enabling HTW (post-submission)

This project is intentionally self-contained and does not require external APIs to run. If you want to enable external HTW data fetching after submission, follow these steps:

1. Add your key to `.env` (local only):

```
HTW_API_KEY=your-htw-api-key-here
```

2. Add a small client (optional): `code/htw_client.py` which reads `HTW_API_KEY` from the environment, performs requests with timeouts and retries, and raises clear errors if the key is missing. Keep calls conditional so the agent falls back to local-only behavior when no key is present.

3. Never commit `.env` or real keys to the repository. Use a secrets manager in CI/prod.

If you'd like, I can add a minimal `code/htw_client.py` and wire it into `agent.py` behind an environment check.
