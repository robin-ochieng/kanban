"use client";

import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import clsx from "clsx";
import { getChatHistory, sendChat, type ChatMessage } from "@/lib/api";
import type { BoardData } from "@/lib/kanban";

interface Props {
  onBoardChange: (board: BoardData) => void;
}

export const AIChatSidebar = ({ onBoardChange }: Props) => {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const scrollAnchorRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    getChatHistory()
      .then((history) => {
        if (!cancelled) setMessages(history);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load chat history",
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    scrollAnchorRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, thinking, open]);

  const submit = async (text: string) => {
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setInput("");
    setThinking(true);
    setError(null);
    try {
      const response = await sendChat(text);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: response.reply },
      ]);
      onBoardChange(response.board);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat failed");
    } finally {
      setThinking(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || thinking) return;
    void submit(trimmed);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      const trimmed = input.trim();
      if (trimmed && !thinking) {
        void submit(trimmed);
      }
    }
  };

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open AI assistant"
        className="fixed bottom-6 right-6 z-50 rounded-full bg-[var(--secondary-purple)] px-5 py-3 text-xs font-semibold uppercase tracking-[0.2em] text-white shadow-[var(--shadow)] transition hover:opacity-95"
      >
        Ask AI
      </button>
    );
  }

  return (
    <aside
      aria-label="AI assistant"
      className="fixed right-0 top-0 z-50 flex h-screen w-full max-w-[400px] flex-col border-l-4 border-[var(--accent-yellow)] bg-white shadow-[var(--shadow)]"
    >
      <header className="flex items-center justify-between border-b border-[var(--stroke)] px-5 py-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
            AI Assistant
          </p>
          <h2 className="font-display text-xl font-semibold text-[var(--navy-dark)]">
            Chat
          </h2>
        </div>
        <button
          type="button"
          onClick={() => setOpen(false)}
          aria-label="Close AI assistant"
          className="rounded-full border border-[var(--stroke)] px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)] transition hover:border-[var(--primary-blue)] hover:text-[var(--primary-blue)]"
        >
          Close
        </button>
      </header>

      <div className="flex-1 overflow-y-auto px-5 py-4">
        {messages.length === 0 && !thinking && (
          <p className="text-sm leading-6 text-[var(--gray-text)]">
            Start a conversation. Ask the AI to add a card, move it, or rename a
            column — it works on your board directly.
          </p>
        )}
        <ul className="space-y-3">
          {messages.map((msg, index) => (
            <li
              key={index}
              className={clsx(
                "flex",
                msg.role === "user" ? "justify-end" : "justify-start",
              )}
            >
              <div
                data-role={msg.role}
                className={clsx(
                  "max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6",
                  msg.role === "user"
                    ? "bg-[var(--secondary-purple)] text-white"
                    : "bg-[var(--surface)] text-[var(--navy-dark)]",
                )}
              >
                {msg.content}
              </div>
            </li>
          ))}
          {thinking && (
            <li className="flex justify-start">
              <div
                role="status"
                className="rounded-2xl bg-[var(--surface)] px-4 py-3 text-sm italic text-[var(--gray-text)]"
              >
                AI is thinking...
              </div>
            </li>
          )}
        </ul>
        <div ref={scrollAnchorRef} />
      </div>

      {error && (
        <div
          role="alert"
          className="border-t border-[var(--stroke)] bg-[var(--secondary-purple)]/10 px-5 py-3 text-sm text-[var(--secondary-purple)]"
        >
          {error}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="border-t border-[var(--stroke)] px-5 py-4"
      >
        <textarea
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask the AI..."
          rows={2}
          disabled={thinking}
          aria-label="Message"
          className="w-full resize-none rounded-2xl border border-[var(--stroke)] bg-white px-4 py-3 text-sm text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)] focus:ring-2 focus:ring-[var(--primary-blue)]/30 disabled:opacity-50"
        />
        <div className="mt-3 flex items-center justify-between">
          <span className="text-xs text-[var(--gray-text)]">
            Enter to send, Shift+Enter for a newline
          </span>
          <button
            type="submit"
            disabled={thinking || !input.trim()}
            className="rounded-full bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-white transition hover:opacity-95 disabled:opacity-50"
          >
            Send
          </button>
        </div>
      </form>
    </aside>
  );
};
