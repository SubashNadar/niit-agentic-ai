# ResearchHub — Demo Script

A run-of-show for demoing the app, ordered scenario by scenario, plus a "how it works"
explanation under each one so you can answer follow-up questions on the spot. See
`PROJECT_FLOW.md` for the plain user-facing flow and `HANDOVER.md`/`GAP_ANALYSIS.md` if
you need the deeper technical record.

This environment has **both Azure OpenAI and Auth0 configured for real** (check
`src/backend/.env` / `src/frontend/.env.local` if you're unsure) — so this script assumes
a fully live demo. Everything still works with either or both switched off; see
"If something breaks mid-demo" at the end.

---

## Before you start (5 min before the audience joins)

```bash
docker compose up -d postgres
cd src/backend && uv run alembic upgrade head && uv run python scripts/seed_dev_data.py
uv run uvicorn app.main:app --reload --port 8000     # check http://localhost:8000/health

cd src/frontend && npm run dev                        # http://localhost:3000
```

- Confirm `/health` returns 200.
- Log in once yourself first to confirm your Auth0 test user actually has the
  `access:llm` permission assigned (STRATEGY.md's premium gate) — if it doesn't, you'll
  see `answer_mode: fallback` even while logged in, which is correct behavior but you
  don't want to discover that live.
- Have `test-fixtures/researchhub-upload-test.pdf` ready in your file picker for the
  upload scenario.
- Optional: run `cd src/backend && uv run python scripts/run_eval.py` once beforehand so
  you have a fresh scorecard to show if asked "how do you know it actually works?"

---

## 0. The 30-second pitch

> "ResearchHub answers natural-language questions over a corpus of academic papers. It
> doesn't just do RAG — it decides *per question* whether to hit a SQL database for facts
> like citation counts, search the papers semantically for concepts, or both — and every
> answer is streamed live with visible routing, retrieval, and citation-verification
> steps, not just a spinner and a wall of text at the end."

---

## 1. Log in

**Do:** Open `http://localhost:3000`, click "Log in with Auth0", complete the Auth0
hosted login. You'll land on `/ask`.

**Why this comes first:** every page except the login screen (`/ask`, `/papers`, paper
detail) is wrapped in an `AuthGate` — there's no way to browse papers or ask a question
without logging in first, so this isn't optional setup, it's step one of the demo itself.

**How it works (if asked):** this is a client-side-only Auth0 SPA login (PKCE flow, no
client secret anywhere — a secret can't safely ship to browser JS). It's worth
distinguishing from scenario 9 below: *being logged in* only controls whether you can use
the app at all; it's a separate, later check (the `access:llm` permission on your token)
that controls whether your questions get the real Azure OpenAI path or the offline
fallback.

---

## 2. Browse the corpus (`/papers`)

**Do:** Open `/papers`. Filter by year (e.g. `2019`), then by author (e.g. `Vaswani`).

**Expect:** 6 seeded papers (Attention Is All You Need, FlashAttention, BERT, Sparse
Transformers, Linear Attention, Efficient Attention Mechanisms), filterable by
year/venue/author/keyword. Click into one to see its citation graph (which papers cite it
/ which it cites).

**How it works:** This is a plain PostgreSQL-backed REST API
(`GET /api/v1/papers`) — no LLM involved at all. It's the "structured metadata" half of
the system: authors, venues, keywords, and a citation graph, all queryable without ever
touching a language model. This is what the SQL route (next scenario) queries under the
hood.

---

## 2a. (Optional) Live external citation enrichment — the MCP client

Skip this unless `MCP_SERVER_URL` is set (it isn't by default — same opt-in pattern as
GROBID in 8a). This proves the README's "external academic API integration (MCP)"
deliverable is real, not the `NotImplementedError` stub it used to be.

**Setup (do this before the demo, needs no server to stand up):**
```bash
# in src/backend/.env
MCP_SERVER_URL=https://api.semanticscholar.org/graph/v1
# MCP_API_KEY= (optional — raises Semantic Scholar's unauthenticated rate limit; not required)
```
Restart the backend after editing `.env`. No container to start — this calls Semantic
Scholar's public API directly over HTTPS, unlike GROBID which needs a local service.

**Do:** Open a seeded paper's detail page from scenario 2 — "Attention Is All You Need"
(`/papers/2`) is the best pick. Point at the DOI/arXiv line, then look for a new "N
citations on Semantic Scholar" link next to it.

**Expect — be ready for either outcome, both are worth narrating honestly:**
- **The real positive case:** a live Semantic Scholar paper ID and citation count (tens
  of thousands+ for this paper) that don't match the local seed data's `citation_count`
  number — proof it's a genuine outbound call, not a static field. This paper's
  `doi` field is a synthetic placeholder (`10.5555/nips2017.7181` — an intentionally
  unresolvable prefix reserved for examples) but its `arxiv_id` is the *real* arXiv
  identifier (`arXiv:1706.03762`), so the module tries the DOI first, gets a 404, and
  falls back to the arXiv ID automatically — this DOI-then-arXiv retry (not just
  "first identifier present") is what makes this seeded paper resolve at all.
- **A quietly-absent citation line:** Semantic Scholar's unauthenticated tier has a low,
  shared rate limit, and this integration deliberately treats a rate-limited (429) or
  failed call exactly like "not configured" — log a warning server-side, show nothing
  extra to the user, never break the page. If this happens, that *is* the demo: pull up
  the backend log line (`Semantic Scholar lookup failed for paper 2 (...); trying next
  identifier if any.`) and point out the page still rendered fine.
All 6 seeded papers follow the same pattern (a synthetic placeholder DOI, `10.5555/...`
or `10.18653/...`, paired with a real arXiv ID for a real, well-known paper — BERT,
FlashAttention, Sparse Transformers, and Linear Attention's underlying papers all
resolve the same way), so any of them can stand in for this scenario if paper 2 happens
to be rate-limited at that moment.

**How it works:** `app/services/integrations/mcp_client.py` calls Semantic Scholar's
public Graph API — a direct REST integration, not a real Model Context Protocol server
(none is deployed in this repo's infra; `call_mcp_tool`'s `tool_name`/`arguments` shape
keeps the door open for a real MCP transport later without changing callers). Wired into
`GET /api/v1/papers/{paper_id}`'s `external_metadata` field. Same dual-path,
never-breaks-the-request pattern as GROBID/reranker/citation-grounding: unset
`MCP_SERVER_URL`, no DOI/arXiv ID on the paper, a network error, a rate limit, or a 404
for an unknown identifier all resolve to the field being omitted — never a 500, never
null-filled junk.

**If asked "why isn't this on the papers list page too?"** — be honest: it's detail-page
only, on purpose — enriching every row of a paginated list would mean one external API
call per row per page load, which doesn't scale and isn't worth it for a browse view.

---

## 3. Ask a factual question — the SQL route

**Do:** Go to `/ask`. Ask:
> "How many citations does BERT have?"

**Expect:** An instant, exact answer ("... has 67821 citations"), and if you open
**Pipeline detail**, you'll see `route: SQL`, confidence ~0.95, no retrieved sources.

Other good factual prompts to have ready: *"Who wrote Attention Is All You Need?"*,
*"List all authors of the FlashAttention paper"*, *"What venue was FlashAttention
published in?"*.

**How it works:** The query never touches an LLM or embedding search. A regex layer
(Stage 1 routing) recognizes obvious metadata-lookup phrasing ("how many citations",
"who wrote", "citation count for", etc.) and short-circuits straight to a deterministic,
rule-based SQL resolver — the same accurate, hallucination-free path regardless of
whether an LLM API key is even configured. This is deliberate: for a fixed metadata
schema, a rule-based lookup is *more* trustworthy than asking an LLM to write SQL.

---

## 4. Ask a conceptual question — the RAG route

**Do:**
> "Explain how flash attention improves memory efficiency."

**Expect:** The answer streams in token-by-token (not all at once), and directly under
the routing badge a live, timestamped trace unfolds in real time — no toggle needed:
routing decision → retrieval started → sources retrieved (with per-source relevance
scores) → tokens streaming → citations verifying one by one → a final confidence score.
Once the answer settles, that trace collapses to a one-line "Show pipeline trace" summary
so a long trace doesn't push the answer below the fold — click it to re-expand if you want
to walk through it again. Separately, the **Pipeline detail** button (top-right of the
chat panel) toggles a sidebar with the same exchange's structured summary — route,
confidence, candidate count, per-source scores, guardrail pass/fail list — handy if you'd
rather point at a static panel than narrate the live feed.

**How it works — this is the core of the app, worth walking through slowly:**
1. **Routing**: no SQL-shaped phrasing is detected, so it falls through to an LLM (or
   offline keyword) classifier that recognizes this as a conceptual question → routes RAG.
2. **Hybrid retrieval**: the query is embedded and searched two ways in parallel — a
   **dense** vector search (pgvector, semantic similarity) and a **sparse** full-text
   search (Postgres BM25-like ranking, catches exact terms like model/dataset names dense
   embeddings can miss). The two ranked lists are combined with **Reciprocal Rank
   Fusion (RRF)** — not a hand-tuned weighted average, so neither signal dominates by
   accident.
3. **Rerank**: the fused candidates pass through a second-stage reranker (a real
   model-backed one if `RERANKER_PROVIDER=cohere` is set, otherwise a deterministic
   lexical scorer) that rewards exact term/number/table matches.
4. **Relevance floor**: chunks below a relevance threshold are dropped, and no single
   paper is allowed to dominate the context (a per-paper cap), so a good answer can
   actually synthesize across multiple papers rather than one paper crowding out the rest.
5. **Generation**: the LLM answers *only* from the retrieved chunks — the system prompt
   explicitly forbids outside/parametric knowledge.
6. **Guardrails (the "citation_verified" ticks you're watching stream in)**: every claim
   in the answer is checked against its cited source chunk with a real entailment
   check — a fast LLM-judge call asking "does this source text actually support this
   claim?" — plus a numeric-fidelity check (do the % / dataset-size / parameter-count
   numbers in the answer actually appear in the source?) and a hallucinated-source check
   (is the cited paper actually one we retrieved?). Anything that fails is marked
   `unverified` in the response — never silently dropped, never silently shipped as if
   verified.

If someone asks *"how do you know it's not just making that up?"* — this guardrail step
is the answer, and scenario 9 below shows the automated scorecard proving it works.

---

## 5. Ask a question that needs both — the HYBRID route

**Do:**
> "Compare methods published in 2022."

**Expect:** `route: HYBRID` in Pipeline detail.

**How it works:** SQL first narrows the candidate paper set (here, papers published in
2022 — just FlashAttention in this corpus), *then* RAG retrieval runs only within that
filtered set. This is what makes "summarize recent transformer-efficiency papers since
2023"-style questions from the original brief actually work — metadata filtering and
conceptual search aren't two separate features, one feeds the other.

---

## 6. Ask something out of scope — the safety net

**Do:**
> "What's the weather today?"

**Expect:** The app doesn't guess — it responds asking you to clarify, with
`route: CLARIFY` and a visibly low confidence score, rather than confidently hallucinating
an answer about a paper that has nothing to do with the question.

**How it works:** Every routing decision carries a confidence score. If it falls below a
threshold (0.6), the system forces `CLARIFY` regardless of what route it guessed — a
deliberate, non-negotiable safety rule (constitution.md: "a confidently-wrong route
produces a confidently-wrong answer — worse than asking a follow-up question").

---

## 7. Multi-turn conversation + the context meter

**Do:** After scenario 4's RAG answer, ask a follow-up without restating context:
> "How does that compare to the original Transformer paper?"

Then keep asking a few more questions and point at the ring/meter near the input box.

**Expect:** The follow-up correctly uses the prior answer as context. The context meter
fills up as the session progresses; once it nears the budget, the app disables input and
offers "Start new session."

**How it works:** The frontend sends the last few exchanges as conversation history with
each request; the backend folds that into the query used for retrieval and generation
(not just generation — so even *retrieval* benefits from context, e.g. "the second one"
resolves correctly). Routing is the deliberate exception: the router sees only this
turn's raw text, never the conversation history. That's not an oversight — Stage 1's
regex short-circuit and Stage 2's offline classifier both scan their whole input, so
without this split, a SQL-flavored earlier turn (like scenario 3's "How many citations
does BERT have?") sitting in history would hijack routing for an unrelated later question
like this one. The meter isn't a flat "6 messages" guess — the backend estimates real
token usage (query + retrieved context + answer) per exchange and reports it back over
SSE, and the frontend sums it against a fixed budget.

---

## 8. Upload your own paper

**Do:** Click the `+` button, upload `test-fixtures/researchhub-upload-test.pdf`. Watch
it go from "processing…" to "ready" in the sidebar (a few seconds). Then ask a question
about its content.

**Expect:** The upload appears under "Your papers" (session-scoped, not the shared
corpus), and once ready, questions can retrieve from it alongside/instead of the shared
6-paper corpus.

**How it works:** The PDF is parsed by GROBID first if it's configured (see scenario 8a
below), falling back automatically to PyMuPDF + pdfplumber for tables otherwise — either
way it's chunked, embedded, and stored, scoped to your browser session via an
`X-Session-Id` header, with a 24-hour expiry and per-session caps (10 files / 20MB each).
**Session isolation is enforced everywhere a paper could leak** — another browser tab with
a different session ID can never see, count, or retrieve from your upload, and your upload
never appears in the public `/papers` browse page (it has no curated bibliographic
metadata to browse).

---

## 8a. (Optional, advanced) GROBID structural parsing

Skip this in a live demo unless you pre-pulled the image and started the container well
before the audience joined — first pull is several GB, and it takes ~30-60s after startup
to report healthy. This scenario proves GROBID is real and wired in, not just that the
plain upload flow in scenario 8 (its automatic fallback) works.

**Setup (do this well before the demo, not live):**
```bash
docker compose --profile ingestion up -d grobid
until curl -sf http://localhost:8070/api/isalive >/dev/null; do sleep 2; done
```
Then set `GROBID_URL=http://localhost:8070` in `src/backend/.env` and restart the backend.

**Do:** Upload a *real, multi-section* paper PDF — not the flat single-page
`researchhub-upload-test.pdf` fixture from scenario 8, since GROBID's whole value is
section structure, which needs an actual Introduction/Methods/Results paper. Wait for it
to reach "ready", then inspect what was actually extracted:
```bash
cd src/backend && uv run python -c "
from app.db.base import SessionLocal
from app.db.models.paper import Paper

db = SessionLocal()
paper = db.query(Paper).order_by(Paper.paper_id.desc()).first()
print('title:', paper.title)
print('venue:', paper.publication_venue, '| year:', paper.publication_year)
print('authors:', [pa.author.name for pa in paper.paper_authors])
for c in paper.chunks[:6]:
    print(f'  [{c.node_type.value}] section={c.section_title!r} type={c.section_type}')
"
```

**Expect:** `title`/`venue`/`year`/`authors` populated from the PDF's real front matter
(GROBID's TEI header) rather than the fallback's "first line of page 1" guess, and chunks
tagged with real section titles (`Introduction`, `Methods`, ...) instead of every
`section=None`.

**How it works:** `grobid_client.py` POSTs the PDF to GROBID's
`/api/processFulltextDocument`, parses the returned TEI XML into STRATEGY.md §1's unified
document schema, and `chunking.py`'s `chunk_grobid_document()` windows each structural
section into chunks carrying that section's real title (`chunk_document`'s fallback path
has no section tree to draw from, so its chunks are always untitled). If `GROBID_URL` is
unset (the default — nothing changes for anyone who hasn't opted in) or the container is
unreachable, `upload_pipeline.py` falls back to the exact PyMuPDF/pdfplumber path scenario
8 demos live — same dual-path shape as the reranker and citation-grounding guardrail.

**If asked "why isn't this visible in the UI?"** — be honest: `section_title` isn't
exposed on the `/api/v1/query` sources yet, so today the only way to see GROBID's output
is a title/author difference in the sidebar or a direct DB check like the one above.

---

## 9. Prove it, don't just claim it — the evaluation scorecard

**Do:** In a terminal:
```bash
cd src/backend && uv run python scripts/run_eval.py
```

**Expect:** A printed report scoring routing accuracy, SQL-answer correctness, retrieval
accuracy (top-1 + mean reciprocal rank), guardrail catch-rate/false-positive-rate,
per-request latency against an 8-second SLO, and (when Azure OpenAI is configured, as it
is in this environment) LLM-judged cross-paper reasoning quality — a PASS/FAIL line per
case, mostly 100% but not manufactured to always be: latency and cross-paper reasoning
are measured against the real pipeline, so an occasional real breach (a slow generation
call, an answer that only partly synthesizes across papers) is expected and is the point
of measuring it, not a bug to hide.

**How it works:** This is a custom evaluation harness (`src/backend/app/eval/`) with
hand-labeled test cases against the real seeded corpus — not mocked, calling the actual
`/api/v1/query` endpoint and the actual guardrail functions. Cross-paper reasoning is the
one metric needing a real generation call plus a real LLM-judge call rather than a
deterministic check: each case names two source-paper-specific facts a good answer must
engage with, and a real Azure OpenAI call judges whether it did — skipped, not scored, in
an offline-fallback environment (there's no free-text prose to judge against a stub
message). It's also wired into the automated test suite (`uv run pytest`), so it's a
genuine regression gate: if a future change breaks retrieval quality, lets a bad claim
through a guardrail, or measurably slows the pipeline, this fails CI, not just "looks
fine in manual testing."

**If asked "has this actually caught a real bug?"** — yes, twice, while building it:
this same eval work found that this environment's Azure chat deployment rejects
`temperature=0`, which meant the citation-grounding guardrail's real LLM-judge path
(§5.7, "the most important guardrail") had been silently falling back to its offline
overlap check on every real call here, never actually running the judge it was built
to run — fixed by dropping the `temperature` override. Concrete proof the harness pays
for itself.

---

## 10. (If asked) the cost-control / access gate

**Do:** Log out, ask a question, point at the answer badge saying `fallback`. Log back
in, ask the same thing, point at `full_ai`.

**How it works:** Auth0 login isn't an access-control wall (everyone can use the app) —
it's a **cost-control gate** on the expensive Azure OpenAI calls. The backend verifies
the Auth0 JWT server-side (RS256/JWKS, no client secret ever involved) and checks for a
specific permission scope. Critically, it **fails open in both directions**: if Auth0
isn't configured at all, if the token is missing/expired/tampered, or if the JWKS
endpoint is slow/unreachable, the request never breaks — it just quietly uses the same
offline fallback path as an anonymous user. `answer_mode` in every response tells you the
truth about which path actually ran, so this is never hidden.

---

## 11. Human-handoff — when the system asks for help (`/escalations`)

**Setup (guaranteed, don't rely on a live guardrail failure mid-demo):**
```bash
cd src/backend && uv run python scripts/seed_demo_escalation.py
```
This inserts one real `pending` escalation row (a HYBRID query where citation-grounding
and numeric-fidelity both failed) directly into the DB — the same shape a real guardrail
failure produces, without depending on the live LLM actually failing a check on cue.

**Do:** Open `/escalations` (nav bar → "Review"). Point out the **Pending** tab, the
failed-guardrail chips, and the route/confidence badge. Click into the row.

**Expect (detail page):** The full packet — the original question, the system's draft
answer (visibly flagged, not hidden), which guardrails failed and why that matters, and
the retrieved sources. Click **Claim for review** — status flips to `in_review` (and
clicking Claim again now 409s, since two reviewers shouldn't work the same packet at
once). Edit the pre-filled answer textarea into a corrected version, add a reviewer note,
click **Mark resolved** — status flips to `resolved` and the corrected answer is shown
read-only, no longer editable.

**How it works:** This is STRATEGY.md §7's human-handoff mechanism made visible and
actionable, not just a queued API record. `POST /api/v1/escalations/{id}/claim` and
`/resolve` are real state-machine transitions (`pending → in_review → resolved`, each
guarded — claiming a non-pending or resolving an already-resolved escalation returns
`409 Conflict`, never a silent overwrite), and the reviewer's corrected answer is stored
back on the record (`resolution_answer`/`resolution_notes`) — STRATEGY.md's "the corrected
answer is stored back as a verified QA pair" line, made real. If a Slack webhook is
configured (`SLACK_ESCALATION_WEBHOOK_URL`), a message posts to that channel the moment
the escalation is created — unset, escalations still queue silently and this UI is how you
find them instead of polling the API.

If asked *"who actually gets paged?"* — be honest: notification today is a single Slack
webhook, not a routed/on-call system, and `suggested_reviewer_expertise` (meant to route a
packet to the right specialist) is still always empty — no logic populates it yet.

---

## Anticipated questions & how to answer them

**"Does this work without any API keys?"**
Yes — every AI-backed step (routing, embeddings, generation, citation-grounding) has a
deterministic offline fallback. The app is fully demoable and testable with zero
configured API keys; that's a hard constitutional requirement (Constitution: "offline-safe
by default"), not an afterthought.

**"What happens if a guardrail fails?"**
The failing claim is marked `unverified` in the response (visible in the UI, never
silently dropped), and the interaction is logged to the escalation queue with the full
conversation, routing trace, and which guardrail(s) failed. A reviewer sees it in
`/escalations` (scenario 11), optionally pinged via Slack the moment it's created, and can
claim it, correct the answer, and resolve it — the human-handoff mechanism for anything
the system isn't confident about.

**"Why not just use one big RAG pipeline for everything?"**
Because SQL-shaped questions (citation counts, "who wrote X") have an exact, verifiable
answer sitting in structured metadata — routing those through an LLM/RAG guess would be
strictly worse and slower than a deterministic database lookup. The router exists
specifically to not force every question through the same expensive, fuzzier path.

**"How do you know retrieval is actually finding the right paper?"**
Point back at scenario 9 — the eval harness measures this directly (top-1 accuracy + mean
reciprocal rank against labeled expected papers), not just "it looks plausible."

**"What's still not built / what would you build next?"**
Be upfront here — see `GAP_ANALYSIS.md` for the full list. External academic API
integration (scenario 2a) is now real — it's a direct Semantic Scholar REST integration,
not an actual Model Context Protocol server (none is deployed anywhere in this repo's
infra), and it's detail-page-only, not wired into the papers list, ingestion, or
escalations yet. GROBID structural PDF parsing (scenario 8a) is now real and wired in,
but equation extraction within it (Nougat) still isn't, and its parsed bibliography isn't
persisted into a citation graph yet — both documented as Phase 2 in `grobid_client.py`.
The escalation reviewer UI (scenario 11) is built, but reviewer routing isn't —
`suggested_reviewer_expertise` is always empty, and notification is a single Slack
webhook, not an on-call/paging system.

**"Why Azure OpenAI and not [Anthropic/other model]?"**
A single documented architecture decision (STRATEGY.md §0): one Azure resource hosting
both a chat and an embeddings deployment keeps credential/config surface minimal, and
every call site treats it as fully optional — the same pattern would apply to swapping in
another provider later.

---

## If something breaks mid-demo

- **Backend down / DB unreachable**: papers/ask pages show a clear "Could not reach the
  API" message instead of crashing — not a great look mid-demo, but not a silent failure
  either. Restart Postgres/`uvicorn` and reload.
- **Azure OpenAI or Auth0 misbehaves**: the app doesn't break — it transparently drops to
  the offline fallback (`answer_mode: fallback`, everyone gets the same deterministic
  offline classifier/retrieval/generation). This is a good recovery talking point, not an
  outage — call it out explicitly: *"the app is designed to degrade gracefully exactly
  like this."*
- **A RAG answer looks awkward**: pull up Pipeline detail and narrate the guardrail
  status honestly — an `unverified` citation showing up live is a *feature* demo of the
  safety net working, not a bug to hide.
