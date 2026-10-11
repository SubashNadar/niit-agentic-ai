interface Props {
  message: string;
}

// Short acknowledgements the planner puts in front of a question. They are not the headline.
const ACKNOWLEDGEMENT = /^(got it|noted|sure|thanks|thank you|ok|okay|great)[.!]\s*/i;

/**
 * Splits the latest message into the headline question and the supporting text under it.
 * An acknowledgement such as "Got it." is dropped, so the question itself becomes the headline.
 */
export function splitQuestion(message: string): { headline: string; body: string } {
  const text = message.trim().replace(ACKNOWLEDGEMENT, "");
  const sentence = text.match(/^[^?.!\n]*[?.!]/);
  if (sentence) {
    return { headline: sentence[0].trim(), body: text.slice(sentence[0].length).trim() };
  }
  const newline = text.indexOf("\n");
  if (newline > 0) return { headline: text.slice(0, newline).trim(), body: text.slice(newline + 1).trim() };
  return { headline: text, body: "" };
}

/**
 * The question on screen, as in the Kinetic orchestration mock: a small eyebrow, a large headline,
 * and the supporting text. The controls for the answer sit in the dock below.
 */
export default function QuestionPanel({ message }: Props) {
  const { headline, body } = splitQuestion(message);

  return (
    <section className="question-panel" aria-live="polite">
      <p className="eyebrow">
        <span className="eyebrow-dot" aria-hidden="true" />
        Planpulse synthesizer
      </p>
      <h2 className="question-headline">{headline}</h2>
      {body && <p className="question-body">{body}</p>}
    </section>
  );
}
