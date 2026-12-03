# Feature Specification: User-Uploaded Paper Ingestion & Scoped Query

**Feature Branch**: `002-user-paper-upload`

**Created**: 2026-09-02

**Status**: Draft

**Input**: User description: "User-uploaded document ingestion and scoped query. Let a user upload their own PDF file(s) through the frontend. The system ingests each uploaded PDF (parsing real text content, and correctly extracting tables/grids present in the PDF, not just plain running text) into the same chunking/embedding/retrieval pipeline used for the seeded corpus, storing the parsed content so it is queryable. The uploader must then be able to ask natural-language questions that are answered ONLY from the paper(s) they personally uploaded (not mixed with the shared seeded 6-paper corpus, and not visible to other users/sessions) via the same RAG/SQL/hybrid query routing, citation-grounding guardrails, and streaming answer UI already built for the seeded corpus. There is no authentication system in this app today, so scoping of 'which papers belong to which uploader' must work on a session/browser basis rather than a login-based user account."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Upload a paper and ask about it (Priority: P1)

A researcher visiting ResearchHub has one or more PDF papers of their own — not part of
the shared seeded library — that they want to ask questions about. They upload the PDF
through the interface, wait for it to be processed, and then ask a natural-language
question. The answer is generated only from the content of the paper(s) they uploaded,
with citations pointing back into that paper.

**Why this priority**: This is the entire feature. Without it there is nothing to test or
demonstrate — every other story is a refinement of this core loop.

**Independent Test**: Upload a single PDF, wait for it to report "ready," ask a question
whose answer is only findable in that PDF's text, and confirm the answer is correct and
cites that paper.

**Acceptance Scenarios**:

1. **Given** a user with no prior uploads, **When** they upload a valid PDF, **Then** the
   system processes it and shows it as available to query within a reasonable time.
2. **Given** a successfully processed uploaded paper, **When** the user asks a question
   whose answer is contained in that paper, **Then** they receive an answer with a citation
   back to the uploaded paper.
3. **Given** an uploaded paper containing one or more tables (e.g., a results/comparison
   table), **When** the user asks a question whose answer is a value from that table,
   **Then** the answer correctly reflects the tabular data, not just surrounding prose.

---

### User Story 2 - Uploaded papers stay private to the uploader (Priority: P1)

A user's uploaded papers must never be answerable to, or visible to, a different user or a
different browsing session. Two people using the app at the same time — or the same person
in two different browser sessions — must not be able to see or query each other's uploads.

**Why this priority**: Without this isolation, the feature is a privacy/data leak, not a
usable feature — someone's proprietary or unpublished paper could otherwise surface in a
stranger's answer or citation list. This must hold as strongly as Story 1's core loop.

**Independent Test**: In two separate browser sessions, upload different papers in each,
then query in session A for something only present in session B's paper — confirm no
match, citation, or content from session B appears.

**Acceptance Scenarios**:

1. **Given** two different browser sessions, each with its own uploaded paper, **When**
   session A asks a question, **Then** only session A's uploaded paper(s) — never session
   B's — are eligible to be retrieved or cited.
2. **Given** a session with uploaded papers, **When** that same session asks a general
   question, **Then** the shared seeded library and the session's own uploads are not
   silently cross-contaminated in a way the user can't distinguish (see FR-010).

---

### User Story 3 - See and manage what was uploaded (Priority: P2)

A user wants to confirm what they've uploaded, see whether a given file finished
processing or failed, and remove an upload they no longer want queryable.

**Why this priority**: Builds trust and usability around Story 1, but the system is
demonstrably valuable even with a minimal version of this (e.g., a simple list) — it is
not on the critical path to prove the core capability works.

**Independent Test**: Upload two PDFs, confirm both appear in a list with correct status,
remove one, and confirm it can no longer be queried or listed.

**Acceptance Scenarios**:

1. **Given** an in-progress upload, **When** the user views their uploads, **Then** they
   can see its processing status (e.g., processing / ready / failed).
2. **Given** a failed upload (e.g., corrupt or unreadable PDF), **When** the user views
   their uploads, **Then** they see a clear failure indication rather than a silent gap.
3. **Given** a ready uploaded paper, **When** the user removes it, **Then** it no longer
   appears in their upload list and is no longer used to answer future questions.

---

### Edge Cases

- What happens when the uploaded file is not a valid PDF, is empty, is password-protected,
  or is a scanned image with no extractable text layer? The system must report a clear
  failure for that file rather than silently producing an empty or wrong-seeming answer.
- What happens when a user asks a question before any of their uploads have finished
  processing? The system must indicate there's nothing ready yet rather than fabricating
  an answer or silently falling back to the shared seeded corpus without saying so.
- What happens when an uploaded PDF is very large (many pages) or contains many/complex
  tables? Processing may take longer, but the user must be able to see that it's still in
  progress rather than the request appearing to hang or fail.
- What happens when the browser session is lost (cookies cleared, different device)? The
  user's prior uploads are no longer reachable from a new/unrecognized session — this is
  expected given session-based (not account-based) scoping, and should not be treated as
  data loss requiring recovery.
- What happens if the same PDF is uploaded twice in the same session? Both are accepted as
  independent uploads (no dedup requirement) unless it materially confuses the user's
  upload list, in which case simple duplicate labeling is sufficient.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Users MUST be able to upload one or more PDF files through the interface
  without needing to create an account or log in.
- **FR-002**: The system MUST extract the readable text content of each uploaded PDF,
  including text located inside tables/grids (not only free-flowing paragraph text), so
  that facts presented in tabular form are answerable.
- **FR-003**: The system MUST process each uploaded PDF into the same searchable form
  (chunked, indexed content) used for the shared seeded paper library, so uploaded papers
  are answerable through the same natural-language query experience.
- **FR-004**: The system MUST report, per uploaded file, whether it is still processing,
  ready to be queried, or failed processing — the user must never be left guessing.
- **FR-005**: When a failure occurs (unreadable file, unsupported format, no extractable
  text, etc.), the system MUST surface a specific, human-readable reason rather than a
  silent or generic failure.
- **FR-006**: The system MUST scope every uploaded paper to the browser session that
  uploaded it. A query made from a given session MUST only be able to retrieve or cite
  content from papers uploaded in that same session.
- **FR-007**: The system MUST NOT make one session's uploaded papers visible, listable, or
  queryable from any other session.
- **FR-008**: Users MUST be able to ask natural-language questions about their uploaded
  paper(s) and receive answers generated using the same routing (conceptual/factual/hybrid),
  citation-grounding, and confidence-handling behavior already used for the seeded library
  — including declining to guess or asking a clarifying question under the same conditions
  that would trigger that behavior for the seeded library.
- **FR-009**: Every answer sourced from an uploaded paper MUST include a citation that
  clearly identifies which uploaded paper (and, where feasible, which part of it) the claim
  came from, on the same terms as citations for the seeded library.
- **FR-010**: When a query's answer draws on both the shared seeded library and the user's
  own uploads, the response MUST make clear which source each cited claim came from, so the
  user is never left unsure whether an answer reflects their own document or the shared
  corpus.
- **FR-011**: Users MUST be able to see a list of the papers they have uploaded in the
  current session, along with each one's processing status.
- **FR-012**: Users MUST be able to remove a previously uploaded paper, after which it is
  immediately excluded from future queries in that session.
- **FR-013**: The system MUST only accept PDF files for upload; non-PDF files MUST be
  rejected with a clear message before any processing is attempted.
- **FR-014**: The system MUST enforce a per-file maximum size of 20 MB and a per-session
  cap of 10 uploaded papers, rejecting any upload that would exceed either limit with a
  clear, specific message.
- **FR-015**: Uploaded papers and their derived content MUST be automatically deleted no
  later than 24 hours after upload, and MUST be immediately excluded from queries once
  deleted, without requiring the user to take any action.

### Key Entities

- **Uploaded Paper**: A PDF a user has submitted for their own use. Tracked separately from
  the shared seeded library's papers. Has an owning session, a processing status
  (processing / ready / failed), a failure reason when applicable, and an upload/expiry
  timestamp. Once ready, it is broken into the same kind of searchable passages as seeded
  papers, including passages drawn from tables.
- **Browser Session**: The unscoped, account-free identity that owns zero or more Uploaded
  Papers. Determines which uploaded papers a given visitor can list, query, or remove.
  Distinct from — and not merged into — the shared seeded paper library.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can go from selecting a PDF to receiving a correct, cited answer about
  its content in under 2 minutes for a typical (under 20-page) paper.
- **SC-002**: 100% of questions whose answer lives in a table/grid within an uploaded PDF
  are answered using that tabular data, not just surrounding narrative text, across a
  representative test set of uploaded papers containing tables.
- **SC-003**: 0% of queries in one browser session ever surface content, citations, or
  answers derived from another session's uploaded papers, verified across repeated
  multi-session testing.
- **SC-004**: 100% of failed uploads show the user a specific, understandable reason within
  the same interaction, with no silent failures.
- **SC-005**: A user can identify, from the upload list alone, the current status of every
  file they've uploaded without needing to ask a question first.

## Assumptions

- Scoping is by anonymous browser session (e.g., a client-held session identifier), not by
  login/account — consistent with the rest of the app, which has no authentication system.
  A new browser, device, or cleared session simply starts with zero uploads.
- Uploaded papers are private working documents, not contributions to the shared seeded
  library — they are never merged into, or made discoverable through, the shared corpus
  other sessions query against.
- Table/grid extraction needs to make tabular facts answerable in natural language; it does
  not need to preserve exact visual layout, styling, or produce a downloadable structured
  export of the table.
- "Processing" may take longer than a typical query response (parsing + chunking +
  embedding a whole document is heavier than answering one question), so an asynchronous
  "processing → ready/failed" status model is expected rather than the upload call itself
  blocking until fully done.
- Per-file size cap (20 MB) and per-session upload cap (10 papers) are reasonable MVP
  defaults sized for individual research papers rather than arbitrarily large documents or
  bulk corpus import; they can be revisited if real usage demands otherwise.
- A 24-hour automatic expiry is a reasonable default for session-scoped, account-free
  working documents — long enough for a single research session, short enough to bound
  storage growth and reduce the privacy exposure of unclaimed uploads. This is independent
  of the underlying browser session's own lifetime.
