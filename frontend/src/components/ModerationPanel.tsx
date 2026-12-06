"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import Modal from "@/components/Modal";
import SearchSelect from "@/components/SearchSelect";
import TagMultiSelect from "@/components/TagMultiSelect";
import { apiFetch, type TagInfo } from "@/lib/api";

interface PendingStory {
  id: string;
  slug: string;
  title: string;
  text: string;
  created_by: string | null;
  created_at: string;
  story_type: string;
  sources: { title: string; url: string | null }[];
  field_tag_ids: number[];
  profession_tag_ids: number[];
  obstacle_tag_ids: number[];
  country_tag_id: number | null;
  age_tag_id: number | null;
  // правка редакторки: заметка что именно изменили
  editor_note: string | null;
  edited_by: string | null;
}

const TYPE_LABELS: Record<string, string> = {
  verified_biography: "официальная история",
  community_story: "история сообщества",
};

export default function ModerationPanel() {
  const [items, setItems] = useState<PendingStory[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  // словари для правки тегов
  const [professions, setProfessions] = useState<TagInfo[]>([]);
  const [fields, setFields] = useState<TagInfo[]>([]);
  const [obstacles, setObstacles] = useState<TagInfo[]>([]);
  const [countries, setCountries] = useState<TagInfo[]>([]);
  const [ages, setAges] = useState<TagInfo[]>([]);

  // окошко публикации: проверка перед финальным шагом
  const [confirming, setConfirming] = useState<PendingStory | null>(null);
  const [pubProfessions, setPubProfessions] = useState<number[]>([]);
  const [pubFields, setPubFields] = useState<number[]>([]);
  const [pubObstacles, setPubObstacles] = useState<number[]>([]);
  const [pubCountry, setPubCountry] = useState<number | null>(null);
  const [pubAge, setPubAge] = useState<number | null>(null);

  // окошко отклонения: причина обязательна
  const [rejecting, setRejecting] = useState<PendingStory | null>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  async function reload() {
    try {
      const data = await apiFetch<PendingStory[]>("/api/v1/moderation/pending");
      setItems(data);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    reload();
    apiFetch<TagInfo[]>("/api/v1/tags?group=professions")
      .then(setProfessions)
      .catch(() => setProfessions([]));
    apiFetch<TagInfo[]>("/api/v1/tags?group=fields")
      .then(setFields)
      .catch(() => setFields([]));
    apiFetch<TagInfo[]>("/api/v1/tags?group=obstacles")
      .then((all) => {
        // сомнения с подтегами как в каталоге: «подтег — категория»
        const byId = new Map(all.map((t) => [t.id, t]));
        const flat = all
          .filter((t) => t.parent_id !== null)
          .map((t) => ({
            ...t,
            name_ru: `${t.name_ru} — ${byId.get(t.parent_id!)?.name_ru ?? ""}`,
          }));
        setObstacles(flat);
      })
      .catch(() => setObstacles([]));
    apiFetch<TagInfo[]>("/api/v1/tags?group=countries")
      .then(setCountries)
      .catch(() => setCountries([]));
    apiFetch<TagInfo[]>("/api/v1/tags?group=age_categories")
      .then(setAges)
      .catch(() => setAges([]));
  }, []);

  function openConfirm(s: PendingStory) {
    // стартуем с тегов авторки: если всё верно — просто подтвердишь
    setPubProfessions(s.profession_tag_ids ?? []);
    setPubFields(s.field_tag_ids ?? []);
    setPubObstacles(s.obstacle_tag_ids ?? []);
    setPubCountry(s.country_tag_id);
    setPubAge(s.age_tag_id);
    setConfirming(s);
  }

  async function publish() {
    if (!confirming) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/moderation/${confirming.id}/publish`, {
        method: "POST",
        body: JSON.stringify({
          field_tag_ids: pubFields,
          profession_tag_ids: pubProfessions,
          obstacle_tag_ids: pubObstacles,
          country_tag_id: pubCountry,
          age_tag_id: pubAge,
        }),
      });
      setNotice("история опубликована");
      setConfirming(null);
      await reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function reject() {
    if (!rejecting) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/api/v1/moderation/${rejecting.id}/reject`, {
        method: "POST",
        body: JSON.stringify({ reason: reason.trim() }),
      });
      setNotice("история отклонена, писательница получит уведомление с причиной");
      setRejecting(null);
      setReason("");
      await reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <h1>модерация историй</h1>
      <p>здесь появляются истории до публикации</p>
      {notice ? <p role="status">{notice}</p> : null}
      {error ? <p>{error}</p> : null}

      {items === null ? (
        <p>загружаем…</p>
      ) : items.length === 0 ? (
        <p>новых историй нет</p>
      ) : (
        items.map((s) => (
          <article key={s.id}>
            <h2>{s.title}</h2>
            <p>
              {new Date(s.created_at).toLocaleString("ru-RU")} ·{" "}
              {TYPE_LABELS[s.story_type] ?? s.story_type}
            </p>
            {s.editor_note ? (
              <p role="note" style={{ border: "1px dashed var(--border)", padding: "0.5rem" }}>
                <b>от редакторки:</b> {s.editor_note}
              </p>
            ) : null}
            {s.text.split(/\n{2,}/).map((p, i) => (
              <p key={i}>{p}</p>
            ))}
            {s.sources.length > 0 ? (
              <div>
                <b>источники:</b>
                <ul>
                  {s.sources.map((src, i) => (
                    <li key={i}>
                      {src.url ? (
                        <a href={src.url} rel="noopener noreferrer">
                          {src.title}
                        </a>
                      ) : (
                        src.title
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            <p>
              <button type="button" onClick={() => openConfirm(s)}>
                опубликовать
              </button>{" "}
              <button
                type="button"
                onClick={() => {
                  setRejecting(s);
                  setReason("");
                }}
              >
                отклонить
              </button>
            </p>
          </article>
        ))
      )}

      <p>
        <Link href="/">← на главную</Link>
      </p>

      {confirming ? (
        <Modal title="опубликовать историю?" onClose={() => setConfirming(null)}>
          <p>ты точно всё проверила? после публикации история появится в каталоге</p>
          <p>при необходимости поправь данные — если всё соответствует, просто подтверди:</p>
          <TagMultiSelect
            label="профессии"
            options={professions}
            selected={pubProfessions}
            onChange={setPubProfessions}
            placeholder="искать профессии"
          />
          <TagMultiSelect
            label="сферы деятельности"
            options={fields}
            selected={pubFields}
            onChange={setPubFields}
            placeholder="искать сферы"
          />
          <TagMultiSelect
            label="сомнения героини"
            options={obstacles}
            selected={pubObstacles}
            onChange={setPubObstacles}
            placeholder="искать сомнения"
          />
          <SearchSelect
            label="страна"
            value={pubCountry}
            onChange={setPubCountry}
            options={countries}
            placeholder="выбрать страну"
          />
          <label style={{ display: "block" }}>
            возрастная категория героини:{" "}
            <select
              value={pubAge ?? ""}
              onChange={(e) => setPubAge(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">не указано</option>
              {ages.map((tag) => (
                <option key={tag.id} value={tag.id}>
                  {tag.name_ru}
                </option>
              ))}
            </select>
          </label>
          <p>
            <button type="button" onClick={() => setConfirming(null)}>
              вернуться
            </button>{" "}
            <button type="button" disabled={busy} onClick={publish}>
              да, уверена — опубликовать
            </button>
          </p>
        </Modal>
      ) : null}

      {rejecting ? (
        <Modal title="отклонить историю" onClose={() => setRejecting(null)}>
          <p>напиши что не так: этот текст придёт писательнице в уведомлении</p>
          <label style={{ display: "block" }}>
            причина:{" "}
            <textarea
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              rows={3}
              maxLength={500}
              placeholder="например: история слишком короткая, не хватает подробностей"
            />
          </label>
          {reason.trim().length === 0 ? <p>без причины отклонить нельзя</p> : null}
          <p>
            <button type="button" onClick={() => setRejecting(null)}>
              вернуться
            </button>{" "}
            <button
              type="button"
              disabled={busy || reason.trim().length === 0}
              onClick={reject}
            >
              отклонить с причиной
            </button>
          </p>
        </Modal>
      ) : null}
    </main>
  );
}
