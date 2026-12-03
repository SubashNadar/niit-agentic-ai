# Feature Specification: Graphite Workspace Redesign

**Feature Branch**: `004-graphite-workspace-redesign`

**Created**: 2026-09-09

**Status**: Draft

**Input**: User description: "Redesign the ResearchHub frontend to adopt the 'VectorDesk' mockup's visual design system and navigation shell (mockup reference: a published design artifact). Scope, per user decisions: (1) Adopt the mockup's 'Graphite' dark theme design system wholesale — near-black panel colors, one orange accent, Sora/IBM Plex Sans/JetBrains Mono typefaces, its button/badge/card/list-row/chat-bubble/citation-superscript styles, and its topbar + left-sidebar app shell — replacing the current 'Broadsheet' red/black/cream theme entirely. (2) Restructure primary navigation into the mockup's sidebar sections, mapped onto real ResearchHub functionality: Overview (new dashboard), Knowledge/Documents (existing Papers browser), Chats (existing ask flow), Skills (new), Guards (new, editable guardrail rules), Usage (new analytics), Settings (existing, extended with a theme/typeface picker). (3) Skills and Guards are new features: Skills are user-authored named instructions a user can create/edit/delete and attach to a chat; Guards are user-editable content rules layered on top of (not replacing) the existing fixed guardrails, enforced via the same real, dual-path (model-backed / offline-safe) pattern already used by citation-grounding — never a silent no-op. Usage is a real analytics page reading from existing stored query/escalation data. (4) Restructure the chat screen to replace the current side-rail pipeline inspector with a resizable bottom dev-tools dock (tabs: Sources, Retrieval, Context, Guards), fed by the same real pipeline/citation data already available today. (5) Everything must stay real/offline-safe; pure frontend conveniences (command palette, theme picker) are acceptable as UI-only if called out explicitly rather than faking data. Not in scope: existing auth, existing Papers/upload backend, existing routing/retrieval/SQL/hybrid pipeline, and existing escalation flow — this feature only adds Skills/Guards/Usage/Overview pages and reskins/restructures the UI shell around them."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consistent workspace theme and navigation (Priority: P1)

A signed-in researcher opens ResearchHub and finds a single, consistent dark
workspace theme and a persistent navigation shell (top bar + left sidebar)
that lets them jump between Documents, Chats, and Settings without a full
page reload, replacing today's disconnected page-by-page styling.

**Why this priority**: Everything else in this feature (Skills, Guards,
Usage, the new dock) is a new destination hung off this shell. Without the
shell and the theme, none of the later stories have anywhere to live. It is
also the lowest-risk slice: a visual and navigational change with no new
data model.

**Independent Test**: Can be fully tested by logging in, confirming every
screen (login, documents, chats, settings) renders with the same color
palette, typefaces, and component styles, and confirming the sidebar can
switch between Documents/Chats/Settings while the top bar and sidebar stay
in place.

**Acceptance Scenarios**:

1. **Given** a signed-in user on any page, **When** they view the screen,
   **Then** the page uses the new dark theme's colors, typefaces, and
   component styles (buttons, badges, cards) with no remnants of the
   previous theme.
2. **Given** a signed-in user on the Documents page, **When** they click
   "Chats" in the sidebar, **Then** the Chats screen loads in the same
   shell without a full page reload, and the sidebar shows Chats as the
   active section.
3. **Given** a signed-in user, **When** they open Settings, **Then** they
   can choose between the shipped theme/typeface options and see the choice
   take effect immediately and persist across a page reload on the same
   device.

---

### User Story 2 - Inspect an answer without leaving the conversation (Priority: P2)

While chatting, a researcher wants to check where an answer's claims came
from, how confident the retrieval was, and whether any guardrail flagged
it — all without losing their place in the conversation. Today this lives
in a side rail; this story moves it into a dock the user can open, resize,
or collapse at the bottom of the chat.

**Why this priority**: This is the highest-value change to the existing
core workflow (asking questions) and depends only on the shell from Story 1,
not on the new Skills/Guards features.

**Independent Test**: Can be fully tested by asking a question in a chat,
opening the dev-tools dock, switching between its Sources, Retrieval, and
Context tabs, and confirming each shows the same data the current side rail
shows today, then resizing and collapsing the dock.

**Acceptance Scenarios**:

1. **Given** an answered question in a chat, **When** the user opens the
   dev-tools dock, **Then** the Sources tab lists the same source
   documents/citations the answer used.
2. **Given** the dock is open, **When** the user switches to the Retrieval
   or Context tab, **Then** they see the same retrieval-confidence and
   context-composition information available today, without re-sending the
   question.
3. **Given** the dock is open, **When** the user drags its top edge or
   clicks collapse, **Then** the dock resizes or hides and the chat
   transcript reflows to use the freed space.

---

### User Story 3 - Give the assistant a reusable instruction (Priority: P3)

A researcher who frequently asks the same kind of question (e.g., "always
summarize findings as bullet points with confidence levels") wants to save
that instruction once, as a named "Skill," and attach it to a chat so every
answer in that chat follows it — instead of retyping the instruction every
time.

**Why this priority**: Net-new capability with real user value, but it is
additive to chat rather than a prerequisite for it, so it can ship after the
shell and the dock.

**Independent Test**: Can be fully tested by creating a Skill with a
specific instruction, attaching it to a new chat, asking a question, and
confirming the answer follows the instruction; then editing or deleting the
Skill and confirming the change is reflected the next time it's used.

**Acceptance Scenarios**:

1. **Given** a user on the Skills page, **When** they create a Skill with a
   name and an instruction, **Then** it appears in their Skills list and is
   available to attach to a chat.
2. **Given** a chat with a Skill attached, **When** the user asks a
   question, **Then** the answer reflects the attached Skill's instruction.
3. **Given** an attached Skill, **When** the user detaches or deletes it,
   **Then** subsequent answers in that chat no longer follow the removed
   instruction, and the chat clearly shows the Skill is no longer attached.

---

### User Story 4 - Add a custom content rule (Priority: P4)

A researcher wants the assistant to additionally enforce a rule specific to
their own use (e.g., "never speculate about a paper's funding source"), on
top of the system's existing built-in accuracy checks — without having to
ask an engineer to hard-code it.

**Why this priority**: Extends the existing guardrail system rather than
replacing it, and depends on the dock's Guards tab (Story 2) to be
inspectable, so it naturally follows Stories 1–3.

**Independent Test**: Can be fully tested by creating a Guard with a rule
and a "refuse" or "warn" behavior, asking a question that violates the
rule, and confirming the answer is refused or flagged with a visible
warning; then disabling the Guard and confirming the same question is no
longer affected by it.

**Acceptance Scenarios**:

1. **Given** a user on the Guards page, **When** they create a Guard with a
   rule and choose "refuse," **Then** a subsequent answer that violates the
   rule is blocked and the user sees why.
2. **Given** the same Guard set to "warn" instead, **When** an answer
   violates the rule, **Then** the answer is still delivered but flagged
   with a visible warning naming the Guard.
3. **Given** a disabled Guard, **When** an answer would have violated its
   rule, **Then** the answer is unaffected by that Guard (existing built-in
   guardrails still apply as they do today).
4. **Given** the system is running without a configured external
   AI-judging service, **When** a Guard's rule is evaluated, **Then** the
   evaluation still runs using a deterministic fallback check rather than
   being silently skipped.

---

### User Story 5 - See workspace activity at a glance (Priority: P5)

A researcher (or the team running ResearchHub) wants a single page showing
how the workspace is actually being used — documents indexed, chats held,
and how retrieval/context has performed recently — instead of having to
infer it from individual pages.

**Why this priority**: Valuable but purely observational; nothing else
depends on it, so it is safe to ship last.

**Independent Test**: Can be fully tested by performing a few real actions
(uploading a document, asking a few questions) and confirming the Usage
page's counts and recent-activity figures change to match, using only
data already recorded by the system today.

**Acceptance Scenarios**:

1. **Given** a workspace with existing documents and chat activity, **When**
   the user opens the Usage page, **Then** the counts and figures shown
   match the workspace's actual recorded activity.
2. **Given** a newly uploaded document or newly asked question, **When**
   the user reloads the Usage page shortly after, **Then** the new activity
   is reflected.

---

### Edge Cases

- What happens when a Guard's rule conflicts with or duplicates a built-in
  guardrail (e.g., citation grounding)? Both are evaluated independently;
  if either flags the answer, the more restrictive outcome (refuse over
  warn) applies, matching today's escalation behavior.
- What happens when the AI-judging service used for accuracy checks is
  unavailable or unconfigured? Guard evaluation must still occur via a
  deterministic fallback, never be silently skipped — consistent with how
  the system's existing accuracy checks already behave when unconfigured.
- What happens if a user deletes a Skill or Guard that is currently
  attached to a chat mid-conversation? The chat continues; the removed
  Skill/Guard no longer applies to new turns, and the chat visibly reflects
  that it is no longer attached.
- What happens to the dev-tools dock on a narrow or short browser window?
  The dock can be collapsed entirely, and the chat remains fully usable
  with it collapsed.
- What happens when a user opens the Usage page with no activity yet
  recorded? It shows honest zero/empty states rather than placeholder or
  sample data.
- What happens to a user's theme/typeface choice on a different device or
  browser? It does not carry over — it is remembered per device/browser
  only (see Assumptions).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST present every screen (login, documents,
  chats, skills, guards, usage, settings) using one consistent visual
  design system (color palette, typefaces, and shared component styles for
  buttons, badges, cards, and list rows), with no remaining elements of the
  previous visual theme.
- **FR-002**: The system MUST provide a persistent navigation shell (a top
  bar and a sidebar) present on every authenticated screen, from which a
  user can reach Overview, Documents, Chats, Skills, Guards, Usage, and
  Settings without a full page reload.
- **FR-003**: The sidebar MUST indicate which section is currently active
  and MUST show a live count next to Documents and Chats reflecting the
  user's actual number of each.
- **FR-004**: The system MUST preserve all existing document (paper)
  browsing and upload functionality unchanged in behavior, restyled to the
  new visual design system.
- **FR-005**: The system MUST preserve all existing chat/ask functionality
  unchanged in behavior (routing, retrieval, streaming, citations,
  escalation), restyled to the new visual design system.
- **FR-006**: The system MUST replace the chat screen's side-rail pipeline
  inspector with a bottom dock that the user can resize or collapse, and
  that offers Sources, Retrieval, Context, and Guards tabs backed by the
  same underlying pipeline/citation data currently shown in the side rail.
- **FR-007**: Users MUST be able to create, view, edit, and delete Skills,
  each with a name and an instruction.
- **FR-008**: Users MUST be able to attach or detach one or more of their
  Skills to/from a specific chat, and see which Skills are currently
  attached.
- **FR-009**: When a chat has one or more Skills attached, the system MUST
  apply each attached Skill's instruction when generating answers in that
  chat.
- **FR-010**: Users MUST be able to create, view, edit, enable/disable, and
  delete Guards, each with a name, a rule described in plain language, and
  a behavior of either "refuse" or "warn."
- **FR-011**: The system MUST evaluate every enabled Guard against every
  generated answer, in addition to (not instead of) the system's existing
  built-in guardrails.
- **FR-012**: When an enabled Guard's rule is violated, the system MUST
  either block the answer (behavior "refuse") or deliver the answer with a
  visible warning naming the violated Guard (behavior "warn").
- **FR-013**: Guard evaluation MUST produce a real result whether or not an
  external AI-judging service is configured — using that service when
  available and a deterministic fallback check when it is not — and MUST
  NOT silently skip evaluation in either case.
- **FR-014**: The Guards tab of the chat dock MUST show, for the currently
  inspected answer, the evaluation outcome of every applicable
  guardrail — both built-in and user-created Guards.
- **FR-015**: The system MUST provide a Usage page showing real, currently
  accurate figures for at least: number of documents indexed, number of
  chats held, and recent retrieval/context performance — all derived from
  data the system already records, with no fabricated or sample figures.
- **FR-016**: The system MUST provide a Settings option for a user to
  choose among the shipped theme and typeface options, with the choice
  taking effect immediately and remembered on that device for future
  visits.
- **FR-017**: The system MAY provide purely convenience UI features (such
  as a command palette or keyboard shortcuts) that do not depend on new
  stored data, provided they are not presented as doing anything beyond
  navigation/UI convenience.
- **FR-018**: Skills and Guards MUST be scoped to the user who created
  them; one user's Skills/Guards MUST NOT be visible to or usable by
  another user.

### Key Entities

- **Skill**: A user-authored, named instruction (name + instruction text +
  enabled state) that a user can attach to one or more chats to influence
  how answers in those chats are generated. Owned by the user who created
  it.
- **Guard**: A user-authored content rule (name + plain-language rule text
  + behavior of "refuse" or "warn" + enabled state) evaluated against every
  generated answer for its owner, in addition to the system's existing
  built-in guardrails. Owned by the user who created it.
- **Chat Skill/Guard Attachment**: The association between a chat and the
  Skills/Guards currently applied to it, which can change over the life of
  the chat.
- **Usage Snapshot**: A read-only view over existing recorded activity
  (documents, chats, retrieval/context outcomes) presented on the Usage
  page; it is derived, not separately stored.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of authenticated screens use the new visual design
  system consistently, with zero visible instances of the previous theme's
  colors or typefaces.
- **SC-002**: A user can navigate between Documents, Chats, Skills, Guards,
  Usage, and Settings using only the persistent navigation shell, with each
  switch completing in under 1 second and without a full page reload.
- **SC-003**: A user can create a Skill and see a subsequent chat answer
  follow its instruction within the same session, with no engineering
  assistance required.
- **SC-004**: A user can create a "refuse" Guard and have a rule-violating
  answer blocked on the very next matching question, in both a fully
  configured environment and one running without external AI services
  configured.
- **SC-005**: The Usage page's figures match the workspace's actual
  recorded document/chat activity within one minute of that activity
  occurring, verified by comparing against the Documents and Chats pages
  directly.
- **SC-006**: A user can inspect an answer's sources, retrieval confidence,
  context composition, and guardrail outcomes entirely within the chat
  screen (via the dock), without navigating away from the conversation.

## Assumptions

- Skills and Guards are private to the individual user who creates them;
  there is no shared/team-wide Skills or Guards library in this feature.
- A user's theme and typeface choice is remembered per browser/device (not
  synced across devices or accounts) for this feature; cross-device sync is
  out of scope.
- User-created Guards are evaluated in addition to, and independently of,
  the system's existing built-in guardrails; this feature does not change
  the built-in guardrails' own logic or thresholds.
- The Usage page reuses activity data the system already records today for
  documents, chats, and retrieval/context outcomes; no new tracking
  categories beyond what's needed to display FR-015's figures are in
  scope.
- Purely cosmetic/navigational conveniences shown in the reference mockup
  (e.g., a command palette, keyboard-shortcut list) may be included as
  UI-only features without a backing data model, as long as they are not
  presented as doing more than that.
- The existing authentication, document/upload pipeline, question-routing
  and retrieval pipeline, and human-escalation flow are unchanged by this
  feature apart from restyling.
