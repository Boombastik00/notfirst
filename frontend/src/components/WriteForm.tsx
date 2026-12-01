"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import SearchSelect from "@/components/SearchSelect";
import TagMultiSelect from "@/components/TagMultiSelect";
import { apiFetch, type TagInfo } from "@/lib/api";

interface SourceRow {
  title: string;
  url: string;
}

// окно «истории»: написание официальных исторей с обязательными источниками
export default function WriteForm() {
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [sources, setSources] = useState<SourceRow[]>([{ title: "", url: "" }]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // теги истории: словари и выбранные значения
  const [professions, setProfessions] = useState<TagInfo[]>([]);
  const [fields, setFields] = useState<TagInfo[]>([]);
  const [obstacles, setObstacles] = useState<TagInfo[]>([]);
  const [countries, setCountries] = useState<TagInfo[]>([]);
  const [ages, setAges] = useState<TagInfo[]>([]);
  const [professionIds, setProfessionIds] = useState<number[]>([]);
  const [fieldIds, setFieldIds] = useState<number[]>([]);
  const [obstacleIds, setObstacleIds] = useState<number[]>([]);
  const [countryId, setCountryId] = useState<number | null>(null);
  const [ageId, setAgeId] = useState<number | null>(null);

  useEffect(() => {
    // словари тегов для необязательных полей истории
    apiFetch<TagInfo[]>("/api/v1/tags?group=professions")
      .then(setProfessions)
      .catch(() => setProfessions([]));
    apiFetch<TagInfo[]>("/api/v1/tags?group=fields")
      .then(setFields)
      .catch(() => setFields([]));
    apiFetch<TagInfo[]>("/api/v1/tags?group=countries")
      .then(setCountries)
      .catch(() => setCountries([]));
    apiFetch<TagInfo[]>("/api/v1/tags?group=age_categories")
      .then(setAges)
      .catch(() => setAges([]));
    apiFetch<TagInfo[]>("/api/v1/tags?group=obstacles")
      .then((all) => {
        // сомнения с подтегами: показываем листом как в каталоге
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
  }, []);

  function setSource(i: number, patch: Partial<SourceRow>) {
    setSources((prev) => prev.map((s, idx) => (idx === i ? { ...s, ...patch } : s)));
  }

  function addSource() {
    setSources((prev) => [...prev, { title: "", url: "" }]);
  }

  function removeSource(i: number) {
    setSources((prev) => (prev.length <= 1 ? prev : prev.filter((_, idx) => idx !== i)));
  }

  async function submit() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/api/v1/stories/official", {
        method: "POST",
        body: JSON.stringify({
          title,
          text,
          sources: sources
            .filter((s) => s.title.trim() || s.url.trim())
            .map((s) => ({ title: s.title.trim(), url: s.url.trim() || null })),
          field_tag_ids: fieldIds,
          profession_tag_ids: professionIds,
          obstacle_tag_ids: obstacleIds,
          country_tag_id: countryId,
          age_tag_id: ageId,
        }),
      });
      setNotice("история отправлена на модерацию");
      setTitle("");
      setText("");
      setSources([{ title: "", url: "" }]);
      setProfessionIds([]);
      setFieldIds([]);
      setObstacleIds([]);
      setCountryId(null);
      setAgeId(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const canSubmit = !busy && title.trim().length > 0 && text.trim().length >= 200;

  return (
    <main>
      <h1>официальная история</h1>
      <p>
        такие истории — проверенные биографии: у каждой обязателен хотя бы один источник,
        после отправки их смотрит модераторша
      </p>

      {notice ? <p role="status">{notice}</p> : null}
      {error ? <p>{error}</p> : null}

      <label style={{ display: "block" }}>
        заголовок:{" "}
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          maxLength={200}
          placeholder="о ком эта история"
        />
      </label>

      <label style={{ display: "block" }}>
        текст:{" "}
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={12}
          maxLength={50000}
          placeholder="подробная история, от 200 символов"
        />
      </label>
      {text.trim().length > 0 && text.trim().length < 200 ? (
        <p>нужно ещё хотя бы {200 - text.trim().length} символов</p>
      ) : null}

      <fieldset>
        <legend>о ком эта история (необязательно, можно несколько)</legend>
        <TagMultiSelect
          label="профессии"
          options={professions}
          selected={professionIds}
          onChange={setProfessionIds}
          placeholder="искать профессии"
        />
        <TagMultiSelect
          label="сферы деятельности"
          options={fields}
          selected={fieldIds}
          onChange={setFieldIds}
          placeholder="искать сферы"
        />
        <TagMultiSelect
          label="сомнения, которые преодолела героиня"
          options={obstacles}
          selected={obstacleIds}
          onChange={setObstacleIds}
          placeholder="искать сомнения"
        />
        <SearchSelect
          label="страна"
          value={countryId}
          onChange={setCountryId}
          options={countries}
          placeholder="выбрать страну"
        />
        <label style={{ display: "block" }}>
          возрастная категория героини:{" "}
          <select
            value={ageId ?? ""}
            onChange={(e) => setAgeId(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">не указано</option>
            {ages.map((tag) => (
              <option key={tag.id} value={tag.id}>
                {tag.name_ru}
              </option>
            ))}
          </select>
        </label>
      </fieldset>

      <fieldset>
        <legend>источники (обязательно)</legend>
        {sources.map((s, i) => (
          <div key={i} style={{ marginBottom: "0.4rem" }}>
            <input
              value={s.title}
              onChange={(e) => setSource(i, { title: e.target.value })}
              maxLength={300}
              placeholder={i === 0 ? "название источника" : "ещё один источник"}
              aria-label={`название источника ${i + 1}`}
            />{" "}
            <input
              value={s.url}
              onChange={(e) => setSource(i, { url: e.target.value })}
              maxLength={1000}
              placeholder="ссылка (необязательно)"
              aria-label={`ссылка источника ${i + 1}`}
            />
            {sources.length > 1 ? (
              <button type="button" onClick={() => removeSource(i)} aria-label="убрать источник">
                ×
              </button>
            ) : null}
          </div>
        ))}
        <p>
          <button type="button" onClick={addSource}>
            + источник
          </button>
        </p>
      </fieldset>

      <button disabled={!canSubmit} onClick={submit}>
        отправить
      </button>

      <p>
        <Link href="/">← на главную</Link>
      </p>
    </main>
  );
}
