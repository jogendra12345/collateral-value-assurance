# ADR-0009: LLM abstraction and replay
Status: Accepted        Date: 2026-12-18
## Context
CVA-SPEC.md §8.5 requires LLM providers to be decided by ADR: a demo provider, a bank-hosted model adapter, and replay and fake providers behind one port (§14).

§14 already fixes:
- **The port:** one structured-completion operation (prompt id, prompt version, system text, user text, output JSON schema, maximum tokens, timeout) returning validated structured output. Providers are selected by configuration and never hard-coded. Temperature 0.
- **Validation:** schema validation; one retry passing the validation error; then a visible, retryable failure (§14.1).
- **Replay:** responses keyed by sha256(prompt_id ‖ prompt_version ‖ system ‖ user). `replay` never calls the network, and a miss is an explicit error. The cache is recorded for R1–R8, committed, and re-recorded whenever a prompt or model changes (§14.2).
- **Prompts:** versioned prompt files `<prompt_id>.v<n>`, with the version logged on every call (§14.3).
- **Honesty:** a local or bank-hosted model's golden results are measured and shown as they are (§14.4).

Other requirements that shape the choice:
- **Untrusted text:** document text sent in delimited data blocks; the LLM has no tools, network or write access; structured output only (SEC-40).
- **Output handling:** strict schema validation; output never executed or rendered as raw HTML (SEC-41); grounding through citation verification (SEC-42); injection suite passes (SEC-43).
- **Data minimisation:** only the page text a prompt needs (SEC-44).
- **Limits:** rate limits, maximum tokens and a circuit breaker (SEC-45).
- **Logging:** every call logged in `llm_call` (SEC-92); LLM payloads only in `llm_call`, never in logs (SEC-27).
- **Prompt or model change:** re-record and re-run TST-7/8 (SEC-93).
- **Model card:** `docs/ai-model-card.md` (SEC-91).
- **Fake provider:** MX-6 fake LLM with canned responses, latency and error injection.
- **Tests:**
  - TST-6: adapter contract tests.
  - TST-7: golden run, replay in CI and live nightly.
  - TST-8: adversarial.
  - TST-15: retries.
  - No real external services in tests except the nightly live-LLM golden run (§18.3).
- **Performance:** a 30-page report end to end ≤ 90 s live and ≤ 10 s on replay (NFR-1).
- **Egress:** only the allow-listed LLM endpoint (NFR-8), through Squid (ADR-0007).
- **Honesty:** the demo calls a cloud LLM on synthetic data only (§7).
- **Unknown bank LLM:** the bank's internal LLM and its hosting are unknown (V-4).

Earlier decisions: ports and adapters (ADR-0001); Python + Pydantic strict (ADR-0002); Redis for rate-limit counters (ADR-0004); Squid egress allow-list (ADR-0007).

Project constraint (from the product owner, not CVA-SPEC.md): all demo technology must be free to use (open source or free tier). The stack default names the Anthropic API as the demo provider, which is pay-per-use. The product owner chose a free provider that is still effective at the task.
## Options
1. **Our own `LLMProvider` port with thin adapters (OpenAI-compatible HTTP, replay, fake)** (stack default architecture).
   - Pros:
     - Matches §14 exactly; we control the exact system and user text, so the replay key is exact and stable (SEC-44).
     - No tools are ever passed (SEC-40); Pydantic strict validation with one retry (SEC-41).
     - Small, auditable adapters with shared contract tests (TST-6).
     - One wrapper for `llm_call` logging, rate limits, circuit breaker and timeouts (SEC-45, SEC-92).
     - Egress via `HTTPS_PROXY` (NFR-8).
     - Permissive libraries (httpx BSD-3).
   - Cons: retry, circuit-breaker and logging code is ours and needs tests (TST-15); each new provider protocol needs an adapter.
2. **LiteLLM as a library behind the port.**
   - Pros: one interface for many providers; built-in retries and fallbacks.
   - Cons:
     - Large, fast-moving dependency on the most security-sensitive path (SEC-60, SEC-62).
     - Its request normalisation makes the exact text sent harder to prove (replay key, SEC-44).
     - Still needs our own replay and fake providers.
3. **Pydantic AI behind the port.**
   - Pros: typed structured output with validation retries; provider-agnostic; test model.
   - Cons:
     - Agent- and tool-centred design that we must never use (SEC-40).
     - Its framework builds the messages, which weakens exact replay keying.
     - Young, fast-moving dependency.

Live provider choices considered (all through Option 1's port):
- **Anthropic API** (stack default): effective, but pay-per-use; fails the free constraint.
- **Gemini API free tier** (Flash-class model):
  - Pros: free; strong at document extraction, JSON-schema output and Arabic; offers an OpenAI-compatible endpoint.
  - Cons: low rate limits; free-tier prompts may be used by the provider to improve its products; terms and limits can change.
- **Local open-weight model via Ollama:**
  - Pros: free and fully offline; represents a bank-hosted model.
  - Cons: quality and speed depend on hardware.
- **Groq free tier:** free and fast, but only hosted open-weight models and rate limits.
## Decision
Option 1: our own `LLMProvider` port with thin adapters.
- **Live demo provider: the Gemini API free tier.** Called through the `openai_compatible` adapter using Gemini's OpenAI-compatible endpoint. The model name comes from configuration.
- **Local and bank-hosted profile: Ollama**, running an open-weight model chosen in configuration, called through the same `openai_compatible` adapter. This adapter is the bank-hosted model adapter required by §14.1: bank-hosted servers (vLLM, TGI, Ollama) expose the same protocol.
- **Replay provider and fake provider (MX-6):** in-process adapters.
- **No Anthropic adapter is built in this version.** The port is unchanged, so a paid provider can be added later as a new adapter, through a new ADR.

The free constraint is the deciding reason for the provider. CI and the demo run entirely in replay mode at no cost. The live provider is used only to record the replay cache and for the nightly live golden run.

Recorded rules:
- **The port:** exactly as §14.1. Temperature 0. No tools, functions or network access are ever passed to a model (SEC-40). Output is validated with Pydantic strict models against the prompt's JSON schema, with one retry carrying the validation error, then a visible, retryable failure (SEC-41).
- **Wrapper:** one wrapper in the application layer applies to every provider:
  - writes the `llm_call` row: prompt id/version, provider, model, input hash, latency, tokens and response (SEC-92); payloads never go to logs (SEC-27)
  - enforces rate limits using Redis counters (ADR-0004), maximum tokens, a timeout and a circuit breaker (SEC-45), with values from configuration (ENG-6)
  - retries 429 and 5xx responses with backoff, honouring `Retry-After` (TST-15)
- **Replay key:** sha256 over prompt_id, prompt_version, system and user, each length-prefixed so the separators cannot be ambiguous (§14.2).
- **Replay cache:** committed under `synthetic/replay/`, one JSON file per key, each storing the provider and model that produced it. `replay` never opens a network connection. A miss, or a cached model that differs from the configured model, is an explicit error, which enforces SEC-93 for model changes.
- **Modes:** `record`, `replay` and `live` are selected by configuration (`APP_ENV`, provider profile). CI and the demo use `replay` (§18.3, DP9).
- **Egress:** the Gemini API host is the only LLM host on the Squid allow-list in the demo profile. It is set in configuration (SEC-57) and the adapter uses `HTTPS_PROXY` (NFR-8). The Ollama profile needs no egress.
- **Secrets:** the Gemini API key comes from the environment or a secret store, never from code or the repo (SEC-28).
- **Data:** only synthetic data is ever sent to the Gemini free tier (§7). Production, or any real bank data, uses the bank-hosted profile only.
- **Changes:** a prompt or model change re-records the replay cache and re-runs TST-7/8, with results linked in the pull request (SEC-93).
## Consequences
- Easier:
  - No LLM cost for CI, the demo or development.
  - One HTTP adapter serves both the cloud demo provider and the bank-hosted path, so the bank-hosted path is exercised, not just designed.
  - Exact, auditable prompts and replay keys.
  - Small dependency surface on the security-sensitive path.
  - Swapping provider is a configuration change, or a new adapter for a different protocol.
- Harder:
  - **NFR-1 live (≤ 90 s for a 30-page report) may not be met** on free-tier rate limits. The demo runs in replay (≤ 10 s), so the demo is not affected. Live NFR-1 is measured and reported as it is, or measured later on a paid tier.
  - **Free-tier terms and limits can change without notice.** Recording must throttle and retry on 429s, and a change in terms is a reason to revisit this ADR.
  - **Data use on the free tier:** the provider may use free-tier prompts to improve its products. This is acceptable only because all data is synthetic, and it must be stated in docs/ai-model-card.md (SEC-91).
  - **To verify in an early spike:** whether JSON-schema structured output works through Gemini's OpenAI-compatible endpoint. If it does not, a small Gemini-specific adapter is added behind the same port (no ADR change needed). Also confirm the free tier is available from the demo location.
  - Ollama quality depends on the model and hardware; its golden results are measured and shown honestly (§14.4), not claimed equal to Gemini.
  - The wrapper code (retries, circuit breaker, logging) is ours and needs tests (TST-6, TST-15).
- docs/architecture/stack-defaults.md still names the Anthropic API; it is a proposals file, and this ADR overrides it.
## Affects
§7, §8.5, §9 (`llm_call`), §14.1–14.4, §18.3; SEC-27, SEC-28, SEC-40, SEC-41, SEC-42, SEC-43, SEC-44, SEC-45, SEC-57, SEC-91, SEC-92, SEC-93; MX-6; TST-6, TST-7, TST-8, TST-15; NFR-1, NFR-8; ENG-6; DP9; V-4. Related: ADR-0001, ADR-0002, ADR-0004, ADR-0007. Specs: no module specs exist yet (specs/ is empty); future specs that call the LLM (M1 extraction and method classification, M2 rule verdicts, M4 market-commentary summary) and the platform AI-governance spec follow these rules. Also docs/standards/stack.md (LLM providers entry) and docs/ai-model-card.md (provider, data-use terms, live-NFR-1 caveat).
