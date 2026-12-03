import type { ChatMessage } from "../../types";

interface Props {
  messages: ChatMessage[];
  streaming: boolean;
  suggestions: string[];
  onSuggest: (text: string) => void;
}

/**
 * The transcript. Planpulse replies are white cards with a rose top edge and the brand mark;
 * the customer's messages are dark bubbles on the right. Starter prompts show until the first message.
 */
export default function ChatMessages({ messages, streaming, suggestions, onSuggest }: Props) {
  const customerHasWritten = messages.some((message) => message.role === "user");

  return (
    <div className="messages" role="log" aria-live="polite" aria-label="Conversation">
      {messages.map((message, index) => {
        const isLast = index === messages.length - 1;
        if (message.role === "user") {
          return (
            <div className="msg msg-user" key={index}>
              <div className="msg-bubble">{message.content}</div>
            </div>
          );
        }
        const waiting = streaming && isLast && message.content === "";
        return (
          <div className="msg msg-assistant" key={index}>
            <img className="msg-mark" src="/brand/planpulse-app-icon.svg" alt="" width={36} height={36} />
            <div className="msg-card">
              {waiting ? (
                <span className="thinking" role="status" aria-label="Planpulse is replying">
                  <span />
                  <span />
                  <span />
                </span>
              ) : (
                <p>
                  {message.content}
                  {streaming && isLast && <span className="caret" aria-hidden="true" />}
                </p>
              )}
            </div>
          </div>
        );
      })}

      {!customerHasWritten && !streaming && (
        <div className="starters" aria-label="Ideas to start with">
          {suggestions.map((text) => (
            <button key={text} type="button" className="starter" onClick={() => onSuggest(text)}>
              {text}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
