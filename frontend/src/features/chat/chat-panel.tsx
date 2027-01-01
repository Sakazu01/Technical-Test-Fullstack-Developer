"use client";

import { useEffect, useRef, useState, type FormEvent, type Dispatch, type RefObject, type SetStateAction } from "react";

import { Icon } from "@/components/icon";
import { apiRequest, getErrorMessage } from "@/lib/api";
import { formatDeadline, statusNames, type TaskStatus } from "@/features/tasks/types";

type ChatResult = {
  answer: string;
  data: {
    tasks: { id: string; title: string; status: TaskStatus; deadline: string; assignee: string }[];
  };
};

const suggestions = [
  "Tampilkan tugas yang belum selesai.",
  "Tugas apa yang belum dimulai?",
  "Tugas apa yang sedang dikerjakan?",
  "Berapa jumlah tugas yang sudah selesai?",
  "Tugas apa saja yang tenggatnya hari ini?",
];

type PanelProps = {
  visible: boolean;
  onClose: () => void;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  message: string;
  setMessage: Dispatch<SetStateAction<string>>;
};

export function ChatPanel({ visible, onClose, inputRef, message, setMessage }: PanelProps) {
  const [entries, setEntries] = useState<{ question: string; result: ChatResult }[]>([]);
  const [wide, setWide] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState("");
  const request = useRef<AbortController | null>(null);
  const log = useRef<HTMLDivElement>(null);

  useEffect(() => () => request.current?.abort(), []);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [entries, visible, pending]);

  async function send(question: string) {
    const trimmed = question.trim();
    if (!trimmed || pending) return;
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setMessage("");
    setPending(trimmed);
    try {
      const result = await apiRequest<ChatResult>("/chat", {
        method: "POST",
        body: JSON.stringify({ message: trimmed }),
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      setEntries((history) => [...history, { question: trimmed, result }]);
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(`Pertanyaan gagal dikirim. ${getErrorMessage(cause)}`);
        setMessage((draft) => draft || trimmed);
      }
    } finally {
      if (!controller.signal.aborted) setPending("");
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void send(message);
  }

  return (
    <aside id="task-chat" aria-label="Tanya chatbot" hidden={!visible}
      className={wide ? "chat-panel chat-wide" : "chat-panel"}>
      <header className="chat-heading">
        <Icon name="chat" />
        <h2>Tanya chatbot</h2>
        <button className="icon-button chat-resize" aria-label={wide ? "Perkecil panel" : "Perlebar panel"}
          onClick={() => setWide(!wide)}>
          <Icon name={wide ? "chevronRight" : "chevronLeft"} />
        </button>
        <button className="icon-button" aria-label="Tutup" onClick={onClose}>
          <Icon name="close" />
        </button>
      </header>
      <div className="chat-log" role="log" aria-label="Percakapan" ref={log}>
        {entries.length === 0 && (
          <div className="chat-suggestions" aria-label="Contoh pertanyaan">
            <h3>Apa yang ingin kamu cek?</h3>
            <p className="muted">Tanyakan status, tenggat, atau penanggung jawab tugas.</p>
            {suggestions.map((question) => (
              <button key={question} className="button button-secondary" disabled={!!pending} onClick={() => send(question)}>
                {question}
              </button>
            ))}
          </div>
        )}

        {entries.map(({ question, result }, index) => (
          <div className="chat-exchange" key={index}>
            <p className="chat-question">{question}</p>
            <div className="chat-answer">
              <p>{result.answer}</p>
              {result.data.tasks.length > 0 && (
                <ul>
                  {result.data.tasks.map((task) => (
                    <li key={task.id}>
                      <strong>{task.title}</strong>
                      <div>{statusNames[task.status]} · {task.assignee} · {formatDeadline(task.deadline)}</div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ))}
        {pending && <p className="chat-question">{pending}</p>}
      </div>

      {pending && <p className="muted chat-feedback" role="status">Menyiapkan jawaban…</p>}
      {error && <p className="form-error chat-feedback" role="alert">{error}</p>}
      <form className="chat-form" onSubmit={submit}>
        <label className="field">
          <span className="sr-only">Pertanyaan</span>
          <textarea ref={inputRef} value={message} maxLength={1000} rows={2} placeholder="Tanyakan tentang tugas…"
            onChange={(event) => setMessage(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                void send(message);
              }
            }} />
        </label>
        <button className="button button-primary" type="submit" disabled={!!pending || !message.trim()}>
          <Icon name="send" width={17} height={17} /> Kirim
        </button>
      </form>
    </aside>
  );
}
