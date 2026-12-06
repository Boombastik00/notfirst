"use client";

import { Fragment, useEffect, useState } from "react";
import Link from "next/link";

import Avatar from "./Avatar";
import { apiFetch } from "@/lib/api";

interface CommentItem {
  id: string;
  parent_id: string | null;
  user_id: string;
  display_name: string;
  avatar_url: string | null;
  text: string | null;
  photo_url: string | null;
  is_deleted: boolean;
  created_at: string;
}

interface Props {
  slug: string;
  canComment: boolean;
  userId: string | null;
  role: string | null;
}

const STAFF_ROLES = ["admin", "editor", "moderator"];

// комментарии к истории: один уровень ответов, постмодерация удалением на месте
export default function CommentsSection({ slug, canComment, userId, role }: Props) {
  const [items, setItems] = useState<CommentItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [agree, setAgree] = useState(false);
  const [sending, setSending] = useState(false);
  const [replyTo, setReplyTo] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");
  // фото к новому комментарию и лайтбокс для полноразмерного просмотра
  const [photo, setPhoto] = useState<File | null>(null);
  const [lightbox, setLightbox] = useState<string | null>(null);

  const load = async () => {
    try {
      const data = await apiFetch<{ items: CommentItem[] }>(
        `/api/v1/stories/${slug}/comments`
      );
      setItems(data.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "не получилось загрузить комментарии");
      setItems([]);
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);

  const send = async (body: string, parentId: string | null, file: File | null) => {
    setSending(true);
    setError(null);
    try {
      // фото идёт multipart-ом: json-тело не умеет файлы
      const form = new FormData();
      form.append("text", body);
      if (parentId) form.append("parent_id", parentId);
      if (file) form.append("photo", file);
      await apiFetch(`/api/v1/stories/${slug}/comments`, {
        method: "POST",
        body: form,
      });
      setText("");
      setReplyTo(null);
      setReplyText("");
      setAgree(false);
      setPhoto(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "не получилось отправить");
    } finally {
      setSending(false);
    }
  };

  const remove = async (id: string) => {
    if (!window.confirm("точно удалить комментарий?")) return;
    try {
      await apiFetch(`/api/v1/comments/${id}`, { method: "DELETE" });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "не получилось удалить");
    }
  };

  const canDelete = (c: CommentItem) =>
    userId !== null && (c.user_id === userId || (role !== null && STAFF_ROLES.includes(role)));

  const top = (items ?? []).filter((c) => c.parent_id === null);
  const repliesOf = (id: string) => (items ?? []).filter((c) => c.parent_id === id);
  const fmtDate = (iso: string) =>
    new Date(iso).toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" });

  const renderComment = (c: CommentItem, isReply: boolean) => (
    <li
      key={c.id}
      style={isReply ? { marginLeft: "1.5rem", borderLeft: "2px solid var(--divider)", paddingLeft: "0.75rem" } : undefined}
    >
      <p style={{ marginBottom: "0.15rem", display: "flex", alignItems: "center", gap: "0.4rem" }}>
        <Avatar url={c.avatar_url} name={c.display_name} size="medium" />
        <Link href={`/u/${c.user_id}`}>{c.display_name}</Link>{" "}
        <small style={{ color: "var(--muted)" }}>{fmtDate(c.created_at)}</small>
      </p>
      {c.is_deleted ? (
        <p style={{ color: "var(--muted)" }}>комментарий удалён</p>
      ) : (
        <>
          <p style={{ whiteSpace: "pre-wrap", marginTop: 0, marginBottom: "0.3rem" }}>{c.text}</p>
          {c.photo_url ? (
            <p style={{ marginTop: 0, marginBottom: "0.3rem" }}>
              <button
                type="button"
                onClick={() => setLightbox(c.photo_url!)}
                aria-label="открыть фотографию"
                style={{ padding: 0, border: "1px solid var(--border)", lineHeight: 0 }}
              >
                {/* превью маленькое, клик открывает побольше */}
                <img src={c.photo_url} alt="фото из комментария" style={{ display: "block", maxHeight: "10rem" }} />
              </button>
            </p>
          ) : null}
          <p style={{ marginTop: 0 }}>
            {canComment ? (
              <button
                type="button"
                onClick={() => {
                  setReplyTo(replyTo === c.id ? null : c.id);
                  setReplyText("");
                }}
              >
                ответить
              </button>
            ) : null}
            {canDelete(c) ? (
              <>
                {" "}
                <button type="button" onClick={() => void remove(c.id)}>
                  удалить
                </button>
              </>
            ) : null}
          </p>
          {replyTo === c.id ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (replyText.trim()) void send(replyText, c.id, null);
              }}
            >
              <textarea
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                maxLength={2000}
                rows={3}
                placeholder="поддержать авторку комментария"
                style={{ width: "100%" }}
              />
              <p>
                <button type="submit" disabled={sending || !replyText.trim()}>
                  {sending ? "отправляем…" : "отправить ответ"}
                </button>{" "}
                <button type="button" onClick={() => setReplyTo(null)}>
                  передумать
                </button>
              </p>
            </form>
          ) : null}
        </>
      )}
    </li>
  );

  return (
    <section>
      <h2>комментарии</h2>

      {error ? <p style={{ color: "var(--error)" }}>{error}</p> : null}

      {items === null ? (
        <p>загружаем…</p>
      ) : items.length === 0 ? (
        <p>комментариев пока нет — ваша поддержка может стать первой</p>
      ) : (
        <ul style={{ listStyle: "none", paddingLeft: 0 }}>
          {top.map((c) => (
            <Fragment key={c.id}>
              {renderComment(c, false)}
              {repliesOf(c.id).map((r) => renderComment(r, true))}
            </Fragment>
          ))}
        </ul>
      )}

      {canComment ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim() || photo) void send(text, null, photo);
          }}
        >
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={2000}
            rows={4}
            placeholder="поддержать авторку или поделиться чем отозвалась история"
            style={{ width: "100%" }}
          />
          <p>
            <label>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
              />{" "}
              {photo ? `фото прикреплено: ${photo.name}` : "прикрепить фото (jpg, png, webp, до 5 МБ)"}
            </label>
            {photo ? (
              <>
                {" "}
                <button type="button" onClick={() => setPhoto(null)}>
                  убрать фото
                </button>
              </>
            ) : null}
          </p>
          <p style={{ fontSize: "0.9rem", color: "var(--muted)" }}>
            правила коротко: без оскорблений и травли, без непрошеных советов и оценок, без
            личных данных и ссылок на соцсети. модераторки могут удалять комментарии на месте
          </p>
          <p>
            <label>
              <input
                type="checkbox"
                checked={agree}
                onChange={(e) => setAgree(e.target.checked)}
              />{" "}
              мой комментарий не нарушает правила сообщества
            </label>
          </p>
          <p>
            <button type="submit" disabled={sending || !agree || (!text.trim() && !photo)}>
              {sending ? "отправляем…" : "отправить комментарий"}
            </button>
          </p>
        </form>
      ) : (
        <p>
          <Link href="/login">войдите</Link>, чтобы поддержать авторку комментарием
        </p>
      )}

      {lightbox ? (
        <div
          role="dialog"
          aria-label="фотография"
          onClick={() => setLightbox(null)}
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.8)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 1000,
            cursor: "pointer",
          }}
        >
          <img
            src={lightbox}
            alt="фотография"
            style={{ maxHeight: "90vh", maxWidth: "90vw" }}
          />
        </div>
      ) : null}
    </section>
  );
}
