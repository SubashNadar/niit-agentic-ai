const AGENTS = [
  ["Logistics", "Venue, catering, and vendors"],
  ["Budget", "Allocation and reserve"],
  ["Marketing", "Promotion and registrations"],
  ["Schedule", "Agenda and run-of-show"],
  ["Risk", "Contingencies and permits"],
] as const;

/**
 * Shown while a plan is being drafted. The five specialists run in parallel, so each one is
 * listed as working. No progress or timings are shown, because the server does not report them.
 */
export default function AgentRunList() {
  return (
    <section className="agent-run" aria-label="Planning agents at work">
      <p className="muted small">Drafting with five planning agents in parallel</p>
      <ul>
        {AGENTS.map(([name, scope]) => (
          <li key={name}>
            <span className="agent-dot" aria-hidden="true" />
            <span className="agent-name">{name}</span>
            <span className="muted small">{scope}</span>
            <span className="status-badge working">Working</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
