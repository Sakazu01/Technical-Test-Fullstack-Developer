"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { Icon } from "@/components/icon";
import { Modal } from "@/components/modal";
import { apiRequest, getErrorMessage } from "@/lib/api";
import { formatDeadline } from "@/features/tasks/types";

type ChatResult = {
  answer: string;
  data: {
    tasks: { id: string; title: string; deadline: string; assignee: string }[];
  };
};

const suggestions = [
  "Tampilkan tugas yang belum selesai.",
  "Berapa jumlah tugas yang sudah selesai?",
  "Tugas apa saja yang tenggatnya hari ini?",
];

export function ChatPanel({ onClose }: { onClose: () => void }) {
  const [entries, setEntries] = useState<{ question: string; result: ChatResult }[]>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const request = useRef<AbortController | null>(null);
  const log = useRef<HTMLDivElement>(null);

  useEffect(() => () => request.current?.abort(), []);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [entries]);

  async function send(question: string) {
    const trimmed = question.trim();
    if (!trimmed || pending) return;
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setMessage(trimmed);
    setPending(true);
    try {
      const result = await apiRequest<ChatResult>("/chat", {
        method: "POST",
        body: JSON.stringify({ message: trimmed }),
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      setEntries((history) => [...history, { question: trimmed, result }]);
      setMessage("");
    } catch (cause) {
      if (!controller.signal.aborted) setError(getErrorMessage(cause));
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void send(message);
  }

  return (
    <Modal title="Tanya chatbot" onClose={onClose}>
      {entries.length === 0 && (
        <div className="chat-suggestions" aria-label="Contoh pertanyaan">
          {suggestions.map((question) => (
            <button key={question} className="button button-secondary" disabled={pending} onClick={() => send(question)}>
              {question}
            </button>
          ))}
        </div>
      )}

      <div className="chat-log" role="log" aria-label="Percakapan" ref={log}>
        {entries.map(({ question, result }, index) => (
          <div className="chat-exchange" key={index}>
            <p className="chat-question">{question}</p>
            <div className="chat-answer">
              <p>{result.answer}</p>
              {result.data.tasks.length > 0 && (
                <ul>
                  {result.data.tasks.map((task) => (
                    <li key={task.id}><strong>{task.title}</strong> · {task.assignee} · {formatDeadline(task.deadline)}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ))}
      </div>

      {pending && <p className="muted chat-feedback" role="status">Menyiapkan jawaban…</p>}
      {error && <p className="form-error chat-feedback" role="alert">{error}</p>}
      <form className="chat-form" onSubmit={submit}>
        <label className="field">
          Pertanyaan
          <textarea value={message} maxLength={1000} rows={2} disabled={pending} onChange={(event) => setMessage(event.target.value)} />
        </label>
        <button className="button button-primary" type="submit" disabled={pending || !message.trim()}>
          <Icon name="send" width={17} height={17} /> Kirim
        </button>
      </form>
    </Modal>
  );
}
