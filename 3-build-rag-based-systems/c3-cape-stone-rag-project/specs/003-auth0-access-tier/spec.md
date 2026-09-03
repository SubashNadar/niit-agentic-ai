# Feature Specification: Auth0-Gated AI Access Tier (Degrade, Not Block)

**Feature Branch**: `003-auth0-access-tier`

**Created**: 2026-09-02

**Status**: Draft

**Input**: User description: "Auth0-based access permission gating for the AI chatbot,
cost-control-oriented (degrade, not block). Integrate Auth0 as the identity provider:
users are created and managed in Auth0, and roles/permissions (e.g. a permission granting
access to real LLM-backed answers) are defined and assigned to users inside Auth0. The
frontend authenticates users via Auth0 login; the backend verifies the resulting
Auth0-issued token on each request and checks whether the requesting user carries the
required permission. A user who is not logged in, or is logged in but lacks the required
permission, must NOT be blocked from using the chatbot entirely — they must still receive
a real, useful answer, but generated via the app's existing offline/non-LLM fallback
behavior (the same deterministic behavior the whole system already uses when no LLM API
key is configured) rather than a real Azure OpenAI-backed call. A user who is logged in
and does carry the required permission gets full LLM-backed routing/generation/embeddings
as today. The purpose is protecting LLM API cost/spend, not restricting who can use the
product or see its data — so the gate must never result in an error page, a login wall,
or an empty/broken response for an unpermitted user."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A permitted, logged-in user gets full AI-powered answers (Priority: P1)

A user who has logged in via Auth0 and been granted the "full AI access" permission asks
the chatbot a question and receives the same rich, AI-generated, citation-backed answer
the system already produces today.

**Why this priority**: This is the entire point of granting the permission in the first
place — if a permitted user doesn't reliably get the premium experience, the tier is
worthless.

**Independent Test**: Log in as a user holding the permission, ask a question that
requires real synthesis, and confirm the answer is generated via the full AI path
(matches today's quality/behavior), not the degraded fallback.

**Acceptance Scenarios**:

1. **Given** a user logged in with the required permission, **When** they ask a
   question, **Then** the answer is generated using the system's full AI-powered
   routing/retrieval/generation, exactly as it behaves today for any user.
2. **Given** a permitted user's login session is still valid, **When** they ask several
   questions in a row, **Then** none of them are unexpectedly downgraded to the fallback
   behavior.

---

### User Story 2 - Everyone else still gets a real, useful answer (Priority: P1)

A visitor who has never logged in, or a user who is logged in but was not granted the
permission, asks the chatbot a question. They are never blocked, never shown a login wall
or error, and never left with an empty response — they get a complete answer generated
the same reliable way the whole system already answers questions when no AI provider is
configured at all.

**Why this priority**: This is the actual safety requirement driving the feature — the
point is to control AI cost, not to gatekeep the product. If this fails, the feature
becomes an access-denial wall instead of the cost control it was meant to be, which is
worse than not building it.

**Independent Test**: As a logged-out visitor, and separately as a logged-in user without
the permission, ask the same question that a permitted user asked in Story 1 and confirm
both receive a complete, non-error answer via the fallback behavior.

**Acceptance Scenarios**:

1. **Given** a visitor who has never logged in, **When** they ask a question, **Then**
   they receive a complete answer via the existing fallback behavior — never an error, a
   forced login prompt, or a blank response.
2. **Given** a user who is logged in but does not hold the required permission, **When**
   they ask a question, **Then** they receive the same kind of fallback answer as a
   logged-out visitor, not an error or denial.
3. **Given** the identity provider (Auth0) is temporarily unreachable or slow to respond,
   **When** any user asks a question, **Then** they still receive a complete fallback
   answer rather than the request failing.

---

### User Story 3 - Users can tell which kind of answer they got (Priority: P2)

A user can look at the response and immediately understand whether it was generated with
full AI power or via the fallback behavior, so a difference in answer depth doesn't read
as the product being broken.

**Why this priority**: Builds trust and sets expectations around Stories 1 and 2, but the
cost-control goal is already achieved without it — this is a clarity/UX refinement, not
core to whether the gate works.

**Independent Test**: Compare the response shown to a permitted vs. unpermitted user for
the same question and confirm the mode is visibly distinguishable in the interface.

**Acceptance Scenarios**:

1. **Given** an answer generated via the fallback behavior, **When** it's shown to the
   user, **Then** the interface indicates this is a limited/standard-tier answer rather
   than presenting it identically to a full AI-powered one.
2. **Given** a logged-out visitor, **When** they view the chatbot, **Then** they can see
   how they'd get full AI-powered answers (i.e., that logging in is available and what it
   changes), without being forced through that flow.

---

### Edge Cases

- What happens when a user's Auth0 credential is present but invalid, tampered, or
  expired? It MUST be treated exactly like "no permission" (fallback answer), never as an
  error and never as granted access — a broken or forged credential must not accidentally
  unlock the costly path.
- What happens when Auth0 itself is down or too slow to verify a request in time? The
  request MUST proceed with the fallback behavior rather than failing or hanging (User
  Story 2, Scenario 3).
- What happens when an administrator revokes a user's permission in Auth0 while that user
  has an active login session? The change is expected to take effect the next time the
  user's credential is refreshed, not necessarily on their very next query — see
  Assumptions.
- What happens when a user logs in but Auth0 hasn't yet granted them any permission
  (a brand-new account)? Same as User Story 2 — treated as unpermitted, full fallback
  answer, no error.
- What happens to the existing read-only paper-browsing features (not the chatbot query)?
  They are unaffected — this feature only gates the AI-generation cost path, not access to
  the product or its data.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST allow a user to log in and establish their identity via
  Auth0.
- **FR-002**: The system MUST allow using the chatbot fully without ever logging in —
  login MUST be optional, never a precondition for getting an answer.
- **FR-003**: For every chatbot query, the system MUST determine whether the requester
  currently holds the specific permission that grants full AI-powered answers, based on a
  valid, verified Auth0-issued credential.
- **FR-004**: When the requester holds that permission, the system MUST generate the
  answer using the full AI-powered routing/retrieval/generation behavior exactly as it
  works today.
- **FR-005**: When the requester does not hold that permission — whether logged out,
  logged in without the permission, or presenting an invalid/expired/unverifiable
  credential — the system MUST still generate a complete, real answer using the existing
  non-AI-cost fallback behavior. It MUST NOT return an error, a blank response, or a
  forced login prompt in place of an answer.
- **FR-006**: The system MUST NOT treat an unverifiable, tampered, or expired credential
  as granting the permission — verification failure MUST be treated identically to "no
  permission," never as an error condition and never as implicitly granted access.
- **FR-007**: The system MUST make it visible to the user, in the response or interface,
  which kind of answer they received (full AI-powered vs. fallback), so a difference in
  answer depth is understood rather than mistaken for a malfunction.
- **FR-008**: Management of who holds the permission (creating users, assigning roles/
  permissions) MUST live entirely within Auth0 — the system MUST NOT build a separate,
  parallel in-app mechanism for granting or revoking this permission.
- **FR-009**: The system MUST remain fully answer-capable even when Auth0 is unreachable
  or slow — an identity-provider outage MUST degrade to the fallback behavior, never fail
  the request outright.
- **FR-010**: Users MUST be able to log in and log out directly from the chatbot
  interface.
- **FR-011**: The system MUST NOT require a user to re-authenticate on every single query
  while their login session remains valid.

### Key Entities

- **Authenticated User**: A visitor who has logged in via Auth0. Carries an identity and,
  optionally, the specific permission granting full AI-powered answers. Distinct from an
  anonymous visitor only in that they have a verifiable credential — permission is what
  actually determines behavior, not login status alone.
- **AI Access Permission**: The specific Auth0-managed permission that, when present and
  verified on a request, unlocks the full AI-powered answer path instead of the fallback
  behavior. Assigned and revoked entirely within Auth0.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of queries from unpermitted users (logged out, no permission, or
  invalid credential) receive a complete, real answer — 0% result in an error, blank
  response, or forced login wall.
- **SC-002**: 100% of queries from permitted, logged-in users are answered via the full
  AI-powered path, matching today's answer quality/behavior.
- **SC-003**: Across a representative set of forged, tampered, and expired credentials,
  0% are incorrectly treated as granting the permission.
- **SC-004**: In a side-by-side comparison, users can correctly identify which answer was
  full AI-powered vs. fallback based on the interface alone, without being told.
- **SC-005**: When the identity provider is simulated as fully unreachable, 100% of
  queries still complete successfully via the fallback behavior.

## Assumptions

- A single specific permission is sufficient to represent "full AI access" for v1 — no
  multiple tiers/levels of AI access are required.
- Role/permission assignment (who gets the permission) is configured and managed entirely
  within Auth0's own dashboard/management API by the project owner; this feature does not
  include building an in-app admin screen for that.
- Permission changes made in Auth0 take effect the next time a user's credential is
  refreshed by the normal login/session lifecycle, not necessarily instantaneously within
  an already-active session — this is standard token-based behavior and not something this
  feature needs to work around.
- This feature gates only the chatbot's AI-generation cost path; the existing read-only
  paper-browsing features, which already require no API keys, are unaffected and remain
  open to everyone.
- "Fallback behavior" reuses the system's existing offline/no-API-key behavior as-is
  (deterministic routing/generation) — this feature does not require building a second,
  different degraded experience.
