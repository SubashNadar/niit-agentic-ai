import { useState, type KeyboardEvent } from "react";
import { formatInr } from "../../format";
import type { ChatOptions } from "../../types";
import { CheckIcon, SendIcon } from "./icons";

const NONE = "None";

// Budget tiers shown under the slider, matching the presets the planner offers.
const BUDGET_TIERS: Record<number, string> = {
  10_000: "Seed",
  50_000: "Growth",
  100_000: "Scale",
  250_000: "Enterprise",
};

// How the planner splits the budget (from the specialist shares). Shown so the customer sees where money goes.
const ALLOCATION = [
  { label: "Venue and logistics", share: 40, tone: "logistics" },
  { label: "Promotion", share: 15, tone: "marketing" },
  { label: "Schedule and production", share: 8, tone: "schedule" },
  { label: "Contingency", share: 10, tone: "risk" },
  { label: "Finance and fees", share: 2, tone: "budget" },
  { label: "Reserve", share: 25, tone: "reserve" },
];

interface Props {
  disabled: boolean;
  options: ChatOptions | null;
  ready?: boolean;
  onSend: (text: string) => void;
}

/**
 * The answer area under the question. Depending on the question it shows cards (city, format),
 * a stepper (headcount), a slider with tiers and the planner's split (budget), or chips.
 * The text box is always there, so a custom answer is always possible.
 */
export default function ComposerDock({ disabled, options, ready = false, onSend }: Props) {
  const [draft, setDraft] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [value, setValue] = useState<number | null>(null);

  const presets = options?.choices.map((choice) => Number(choice.value)).filter((n) => !Number.isNaN(n)) ?? [];
  const current = value ?? presets[1] ?? presets[0] ?? 0;

  function submit(text: string) {
    const content = text.trim();
    if (!content || disabled) return;
    setDraft("");
    setPicked([]);
    setValue(null);
    onSend(content);
  }

  function togglePick(choice: string) {
    setPicked((prev) => {
      if (choice === NONE) return prev.includes(NONE) ? [] : [NONE];
      const without = prev.filter((item) => item !== NONE && item !== choice);
      return prev.includes(choice) ? without : [...without, choice];
    });
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit(draft);
    }
  }

  function clamp(next: number): number {
    const min = options?.min ?? 0;
    const max = options?.max ?? Number.MAX_SAFE_INTEGER;
    return Math.min(max, Math.max(min, next));
  }

  const isBudget = options?.mode === "slider";

  return (
    <div className="dock">
      {ready && !disabled && (
        <div className="next-step" role="group" aria-label="Next step">
          <button type="button" className="btn" onClick={() => submit("yes")}>
            Draft the plan
          </button>
          <button type="button" className="chip" onClick={() => submit("change budget")}>
            Change budget
          </button>
          <span className="muted small">Drafting uses one credit.</span>
        </div>
      )}

      {options?.mode === "stepper" && !disabled && (
        <div className="widget headcount" aria-label="Choose a headcount">
          <span className="eyebrow">Target attendees</span>
          <div className="stepper">
            <button type="button" className="step" aria-label="Fewer" onClick={() => setValue(clamp(current - (options.step ?? 1)))}>
              −
            </button>
            <span className="stepper-value tabular">
              {current.toLocaleString("en-IN")}
              <span className="stepper-unit">attendees</span>
            </span>
            <button type="button" className="step" aria-label="More" onClick={() => setValue(clamp(current + (options.step ?? 1)))}>
              +
            </button>
          </div>
          <div className="widget-row">
            {presets.map((preset) => (
              <button key={preset} type="button" className="chip" aria-pressed={current === preset} onClick={() => setValue(preset)}>
                {preset}
              </button>
            ))}
            <button type="button" className="btn btn-sm" onClick={() => submit(String(current))}>
              Use {current.toLocaleString("en-IN")}
            </button>
          </div>
        </div>
      )}

      {isBudget && !disabled && (
        <div className="widget budget" aria-label="Choose a budget">
          <div className="budget-head">
            <div>
              <span className="eyebrow">Estimated allocation</span>
              <p className="budget-figure tabular">
                {formatInr(current)} <span className="muted small">INR target</span>
              </p>
            </div>
          </div>
          <input
            type="range"
            className="slider"
            aria-label="Total budget in rupees"
            min={options.min}
            max={options.max}
            step={options.step}
            value={current}
            onChange={(event) => setValue(Number(event.target.value))}
          />
          <div className="tiers" aria-hidden="true">
            {presets.map((preset) => (
              <span key={preset} className={current === preset ? "tier active" : "tier"}>
                {BUDGET_TIERS[preset] ?? formatInr(preset)}
                <span className="tier-amount tabular">{formatInr(preset)}</span>
              </span>
            ))}
          </div>
          <div className="split" aria-label="Where the budget goes">
            <div className="split-track">
              {ALLOCATION.map((part) => (
                <span key={part.label} className={`split-seg tone-${part.tone}`} style={{ width: `${part.share}%` }} />
              ))}
            </div>
            <ul className="split-legend">
              {ALLOCATION.map((part) => (
                <li key={part.label}>
                  <span className={`swatch tone-${part.tone}`} aria-hidden="true" />
                  {part.label} <span className="tabular muted">{part.share}%</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="widget-row">
            <button type="button" className="btn btn-sm" onClick={() => submit(String(current))}>
              Use {formatInr(current)}
            </button>
          </div>
        </div>
      )}

      {(options?.mode === "single" || options?.mode === "multi") && !disabled && options.kind === "cards" && (
        <div className="card-grid" role="group" aria-label="Choose one">
          {options.choices.map((choice) => (
            <button key={choice.value} type="button" className="choice-card" onClick={() => submit(choice.value)}>
              <span className="choice-title">{choice.label}</span>
              <span className="choice-cta">Choose</span>
            </button>
          ))}
        </div>
      )}

      {(options?.mode === "single" || options?.mode === "multi") && !disabled && options.kind !== "cards" && (
        <div className="widget-row" role="group" aria-label="Quick answers">
          {options.choices.map((choice) =>
            options.mode === "multi" ? (
              <button
                key={choice.value}
                type="button"
                className="chip"
                aria-pressed={picked.includes(choice.value)}
                onClick={() => togglePick(choice.value)}
              >
                {picked.includes(choice.value) && <CheckIcon />}
                {choice.label}
              </button>
            ) : (
              <button key={choice.value} type="button" className="chip" onClick={() => submit(choice.value)}>
                {choice.label}
              </button>
            ),
          )}
          {options.mode === "multi" && (
            <button type="button" className="btn btn-sm" disabled={picked.length === 0} onClick={() => submit(picked.join(", "))}>
              Continue{picked.length > 0 ? ` (${picked.length})` : ""}
            </button>
          )}
        </div>
      )}

      <form
        className="composer"
        onSubmit={(event) => {
          event.preventDefault();
          submit(draft);
        }}
      >
        <label className="visually-hidden" htmlFor="chat-input">
          Your answer
        </label>
        <textarea
          id="chat-input"
          rows={1}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
          disabled={disabled}
          maxLength={2000}
          placeholder={options ? "Pick an option, or type your own answer" : "Describe your event"}
        />
        <button className="send" type="submit" disabled={disabled || !draft.trim()} aria-label="Send message">
          <SendIcon />
        </button>
      </form>
      <p className="fine-print">
        Press <kbd>Enter</kbd> to send, <kbd>Shift</kbd> + <kbd>Enter</kbd> for a new line. Estimates are a starting point;
        confirm prices with vendors before booking.
      </p>
    </div>
  );
}
