"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import Modal from "@/components/Modal";
import { apiFetch } from "@/lib/api";

interface PendingStory {
  id: string;
  slug: string;
  title: string;
  text: string;
  story_type: string;
  sources: { title: string; url: string | null }[];
  country_tag_id: number | null;
  age_tag_id: number | null;
  editor_note: string | null;
  edited_by: string | null;
  created_at: string;
}

const TYPE_LABELS: Record<string, string> = {
  verified_biography: "официальная история",
  community_story: "история сообщества",
};

// рабочее место редакторки: список историй на правку текста
export default function EditingPanel() {
  const [items, setItems] = useState<PendingStory[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // открытое окно правки
  const [story, setStory] = useState<PendingStory | null>(null);
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  // двойное подтверждение отправки
  const [confirming, setConfirming] = useState<PendingStory | null>(null);

  async function reload() {
    try {
      const data = await apiFetch<PendingStory[]>("/api/v1/editing/pending");
      setItems(data);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    void reload();
  }, []);

  function open(s: PendingStory) {
    setStory(s);
    setText(s.text);
    setNote(s.editor_note ?? "");
    setNotice(null);
    setError(null);
  }

  async function save() {
    if (!story) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/api/v1/editing/${story.id}/text`, {
        method: "PUT",
        body: JSON.stringify({ text, note: note.trim() || null }),
      });
      setNotice("правки сохранены, можно отправить модераторше");
      await reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function send() {
    if (!confirming) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/api/v1/editing/${confirming.id}/send`, { method: "POST" });
      setNotice("история ушла модераторше");
      setConfirming(null);
      setStory(null);
      await reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <h1>редактура историй</h1>
      <p>правьте текст: категории выбирает авторка, заголовок не трогаем</p>

      {notice ? <p role="status">{notice}</p> : null}
      {error ? <p>{error}</p> : null}

      {items === null ? (
        <p>загружаем…</p>
      ) : items.length === 0 ? (
        <p>историй на правку нет</p>
      ) : (
        items.map((s) => (
          <article key={s.id}>
            <h2>{s.title}</h2>
            <p>
              {new Date(s.created_at ?? "").toLocaleString?.("ru-RU") ?? ""}
              {TYPE_LABELS[s.story_type] ? ` · ${TYPE_LABELS[s.story_type]}` : ""}
              {s.editor_note ? " · есть правки" : ""}
            </p>
            <p>
              <button type="button" onClick={() => open(s)}>
                открыть для правки
              </button>{" "}
              <button
                type="button"
                onClick={() => setConfirming(s)}
                disabled={!s.editor_note && !s.edited_by}
                title={!s.editor_note && !s.edited_by ? "сначала сохраните правки" : ""}
              >
                отправить модераторше
              </button>
            </p>
          </article>
        ))
      )}

      <p>
        <Link href="/">← на главную</Link>
      </p>

      {story ? (
        <Modal title={`правка: ${story.title}`} onClose={() => setStory(null)}>
          <p style={{ color: "var(--muted)" }}>
            правьте текст истории: что-то убрать, добавить или перефразировать.
            теги и заголовок выбирает авторка — их менять нельзя
          </p>
          <label style={{ display: "block" }}>
            текст:{" "}
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={16}
              maxLength={50000}
              style={{ width: "100%" }}
            />
          </label>
          <label style={{ display: "block" }}>
            заметка для модераторши:{" "}
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              rows={2}
              maxLength={1000}
              placeholder="что конкретно исправили: например, пунктуацию, опечатки, перефразировала вступление"
            />
          </label>

          <p>
            <button type="button" onClick={() => setStory(null)}>
              закрыть
            </button>{" "}
            <button type="button" disabled={busy} onClick={save}>
              {busy ? "сохраняем…" : "сохранить правки"}
            </button>{" "}
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setConfirming(story);
              }}
            >
              сохранить и отправить модераторше
            </button>
          </p>
        </Modal>
      ) : null}

      {confirming ? (
        <Modal title="отправить модераторше?" onClose={() => setConfirming(null)}>
          <p>
            после отправки текст больше нельзя будет править. модераторша увидит
            вашу заметку{note.trim() ? `: «${note.trim()}»` : ""}
          </p>
          <p>
            <button type="button" onClick={() => setConfirming(null)}>
              вернуться
            </button>{" "}
            <button type="button" disabled={busy} onClick={send}>
              да, уверена — отправить
            </button>
          </p>
        </Modal>
      ) : null}
    </main>
  );
}
