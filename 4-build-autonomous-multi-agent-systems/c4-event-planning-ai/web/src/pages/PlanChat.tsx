import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { api, ApiError, streamMessage } from "../api";
import AgentRunList from "../components/chat/AgentRunList";
import ChatMessages from "../components/chat/ChatMessages";
import ChatRail from "../components/chat/ChatRail";
import ComposerDock from "../components/chat/ComposerDock";
import PlanResultCard from "../components/chat/PlanResultCard";
import QuestionPanel from "../components/chat/QuestionPanel";
import { PanelIcon } from "../components/chat/icons";
import { useAuth } from "../auth";
import type { ChatMessage, ChatOptions, ConversationView } from "../types";

const STARTERS = [
  "A one-day AI workshop for 150 people",
  "A college fest for 500 students",
  "A corporate offsite for 80 people",
  "A product launch evening in Bengaluru",
];

/**
 * The event conversation, from the "Planpulse Kinetic" orchestration screen. Planpulse asks one
 * question at a time: the latest question is the headline, its controls sit in the dock, and
 * earlier turns stay in the transcript above.
 */
export default function PlanChat() {
  const { token, refresh } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { conversationId: routeId } = useParams();

  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [status, setStatus] = useState<ConversationView["status"]>("collecting");
  const [options, setOptions] = useState<ChatOptions | null>(null);
  const [planId, setPlanId] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const [drafting, setDrafting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastText, setLastText] = useState<string | null>(null);
  const [railOpen, setRailOpen] = useState(false);
  const [railVersion, setRailVersion] = useState(0);
  const [pendingPrompt, setPendingPrompt] = useState<string | null>(
    (location.state as { prompt?: string } | null)?.prompt ?? null,
  );

  const loadedKey = useRef<string | null>(null);
  const currentId = useRef<string | null>(null);
  const transcriptEnd = useRef<HTMLDivElement>(null);

  function apply(view: ConversationView) {
    currentId.current = view.id;
    setConversationId(view.id);
    setMessages(view.messages);
    setStatus(view.status);
    setOptions(view.options);
    setPlanId(view.plan_id);
  }

  // Open an event from the URL, or start one. The key guard stops React StrictMode from starting two.
  useEffect(() => {
    if (!token) return;
    const key = routeId ?? "new";
    if (loadedKey.current === key) return;
    if (routeId && routeId === currentId.current) return;
    loadedKey.current = key;

    const request = routeId ? api.getConversation(token, routeId) : api.startConversation(token);
    request
      .then((view) => {
        apply(view);
        if (!routeId) navigate(`/chat/${view.id}`, { replace: true, state: location.state });
      })
      .catch((err) => {
        loadedKey.current = null;
        setError(err instanceof ApiError ? err.message : "Could not open this event.");
      });
  }, [token, routeId]);

  // A prompt from the home page is sent once the conversation exists.
  useEffect(() => {
    if (!conversationId || !pendingPrompt) return;
    const prompt = pendingPrompt;
    setPendingPrompt(null);
    navigate(`/chat/${conversationId}`, { replace: true, state: null });
    void send(prompt);
    // send() reads the latest state through the closure; only the conversation id should trigger this.
  }, [conversationId]);

  useEffect(() => {
    transcriptEnd.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [messages, drafting]);

  async function send(text: string) {
    if (!token || !conversationId || streaming || status === "planned") return;

    setError(null);
    setLastText(text);
    setStreaming(true);
    setDrafting(status === "ready" && text.trim().toLowerCase() === "yes");
    setOptions(null);
    setMessages((prev) => [...prev, { role: "user", content: text }, { role: "assistant", content: "" }]);

    let createdPlanId: string | null = null;
    try {
      await streamMessage(token, conversationId, text, (event) => {
        switch (event.event) {
          case "token":
            setMessages((prev) => {
              const next = prev.slice();
              const last = next[next.length - 1];
              next[next.length - 1] = { ...last, content: last.content + event.data.text };
              return next;
            });
            break;
          case "state":
            setStatus(event.data.status);
            setOptions(event.data.options);
            break;
          case "plan_created":
            createdPlanId = event.data.plan_id;
            break;
          default:
            break;
        }
      });
      if (createdPlanId) {
        setPlanId(createdPlanId);
        await refresh();
      }
      setRailVersion((v) => v + 1);
      setLastText(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The connection dropped.");
      setMessages((prev) => (prev.at(-1)?.content === "" ? prev.slice(0, -1) : prev));
    } finally {
      setStreaming(false);
      setDrafting(false);
    }
  }

  // The latest Planpulse message is the question on screen; earlier turns stay in the transcript.
  const last = messages.at(-1);
  const showQuestion = Boolean(last && last.role === "assistant" && last.content !== "" && !streaming && !planId);
  const transcript = showQuestion ? messages.slice(0, -1) : messages;
  const sessionLabel = conversationId ? `Session #${conversationId.slice(0, 6).toUpperCase()}` : "New session";

  return (
    <div className="chat-page">
      <ChatRail
        refreshKey={railVersion}
        activeId={conversationId}
        open={railOpen}
        onClose={() => setRailOpen(false)}
      />
      {railOpen && (
        <button type="button" className="scrim" aria-label="Close past summits" onClick={() => setRailOpen(false)} />
      )}

      <section className="orchestration" aria-label="Plan an event">
        <div className="orchestration-meta">
          <span className="meta-pill">
            <span className="live-dot" aria-hidden="true" />
            Autonomous plan mode
          </span>
          <span className="muted small">{sessionLabel}</span>
          <button type="button" className="meta-button" onClick={() => setRailOpen(true)}>
            <PanelIcon size={16} />
            Past summits
          </button>
        </div>

        <div className="orchestration-scroll">
          <div className="orchestration-column">
            {messages.length === 0 && !error && <p className="muted">Starting a new event</p>}
            <div className="transcript">
              <ChatMessages
                messages={transcript}
                streaming={streaming && !drafting}
                suggestions={STARTERS}
                onSuggest={(text) => void send(text)}
              />
            </div>
            {showQuestion && last && <QuestionPanel message={last.content} />}
            {drafting && <AgentRunList />}
            {error && (
              <div className="notice" role="alert">
                <p>{error}</p>
                {lastText && (
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => void send(lastText)}>
                    Retry
                  </button>
                )}
              </div>
            )}
            {planId && (
              <div className="result-slot">
                <PlanResultCard planId={planId} onChangeBudget={() => void send("change budget")} />
              </div>
            )}
            <div ref={transcriptEnd} />
          </div>
        </div>

        <div className="orchestration-footer">
          <div className="orchestration-column">
            {status === "planned" ? (
              <p className="muted">
                This plan is drafted.{" "}
                <button type="button" className="link-button" onClick={() => navigate("/plans")}>
                  See all events
                </button>
              </p>
            ) : (
              <ComposerDock
                disabled={streaming || !conversationId}
                options={options}
                ready={status === "ready"}
                onSend={(text) => void send(text)}
              />
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
