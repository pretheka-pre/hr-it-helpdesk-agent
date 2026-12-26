# Hardest Part & What I'd Improve

*(Ready to paste into the application form)*

**Hardest part:**
Keeping PII redaction accurate *without* breaking legitimate HR policy numbers, and making sure voice input hits the exact same guardrails as text. A naive currency regex redacts helpful policy stipends like "₹25,000 home office stipend" alongside personal salaries. I solved this with a two-layer output guardrail inside the LangGraph pipeline: (1) dynamically extracting sensitive DB fields (`email`, `phone`, `home_address`, `annual_salary`, `ssn_last4`) from Postgres MCP tool responses during each turn so exact personal values (including Indian comma formats like `16,50,000`) are redacted cleanly, and (2) running a general regex sweep before both JSON output and `edge-tts` speech synthesis. For voice, Gemini transcribes the audio *verbatim first* with a strict anti-instruction prompt so spoken prompt injections are always caught by the shared input guardrail before reaching the agent.

**What I'd improve next:**
1. **Authentication & RBAC:** Bind requests to a logged-in employee SSO session (e.g., Okta JWT) so users can only view their own leave/tickets/assets unless they hold an HR/IT admin role.
2. **Low-latency streaming voice:** Replace batch upload STT/TTS with bidirectional streaming (e.g., LiveKit or WebSockets + VAD) for conversational turn-taking under 1 second.
3. **Evaluation & observability:** Add automated CI regression tests with precision/recall metrics on prompt-injection detection, RAG citation faithfulness, and LangSmith/OpenTelemetry traces.
4. **Live Monday.com sync & idempotency:** Add webhook status updates from Monday.com back into Postgres and duplicate-ticket detection before creating new items.
