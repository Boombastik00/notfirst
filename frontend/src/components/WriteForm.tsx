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

interface RequestItem {
  id: string;
  heroine_name: string;
  profession: string | null;
  age: string | null;
  country: string | null;
  obstacle: string | null;
  obstacle_tag_id: number | null;
  profession_tag_id: number | null;
  age_tag_id: number | null;
  country_tag_id: number | null;
  note: string | null;
  status: string;
  author: { id: string; display_name: string };
  created_at: string;
}

// окно «истории»: написание официальных исторей с обязательными источниками
// писательницы видят сверху заявки пользовательниц и могут взять их в работу
export default function WriteForm({ withAuthorNote = false }: { withAuthorNote?: boolean }) {
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [sources, setSources] = useState<SourceRow[]>([{ title: "", url: "" }]);
  // до трёх фотографий к официальной истории
  const [photos, setPhotos] = useState<File[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // заявки: список и выбранная (по которой пишем)
  const [requests, setRequests] = useState<RequestItem[] | null>(null);
  const [showRequests, setShowRequests] = useState(false);
  const [activeRequest, setActiveRequest] = useState<RequestItem | null>(null);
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
    // заявки видны только писательницам: для остальных запрос тихо 403
    apiFetch<RequestItem[]>("/api/v1/story-requests")
      .then((items) => {
        setRequests(items);
        if (items.length > 0) setShowRequests(true);
      })
      .catch(() => setRequests([]));
  }, []);

  function takeRequest(r: RequestItem) {
    // подставляем данные заявки в форму: их можно править
    setActiveRequest(r);
    setTitle(`история: ${r.heroine_name}`);
    setProfessionIds(r.profession_tag_id ? [r.profession_tag_id] : []);
    setObstacleIds(r.obstacle_tag_id ? [r.obstacle_tag_id] : []);
    setCountryId(r.country_tag_id);
    setAgeId(r.age_tag_id);
    setShowRequests(false);
  }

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
      // официальный сабмит идёт multipart-ом: текст+теги+фото
      const form = new FormData();
      form.append("title", title);
      form.append("text", text);
      form.append(
        "sources",
        JSON.stringify(
          sources
            .filter((s) => s.title.trim() || s.url.trim())
            .map((s) => ({ title: s.title.trim(), url: s.url.trim() || null }))
        )
      );
      for (const f of fieldIds) form.append("field_tag_ids", String(f));
      for (const p of professionIds) form.append("profession_tag_ids", String(p));
      for (const o of obstacleIds) form.append("obstacle_tag_ids", String(o));
      if (countryId) form.append("country_tag_id", String(countryId));
      if (ageId) form.append("age_tag_id", String(ageId));
      if (activeRequest?.id) form.append("story_request_id", activeRequest.id);
      for (const photo of photos) form.append("photos", photo);
      await apiFetch("/api/v1/stories/official", {
        method: "POST",
        body: form,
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
      setPhotos([]);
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
      <p>
        <small>
          история не должна нарушать{" "}
          <Link href="/legal/community-rules">правила</Link>
          {withAuthorNote
            ? ". если ваши 3+ истории одобрят — можно получить префикс писательницы через контакты"
            : ""}
        </small>
      </p>
      <p>
        <small>
          нет идей по содержанию? историю можно написать по{" "}
          <a
            href="#formula"
            style={{ scrollBehavior: "smooth" }}
          >
            формуле
          </a>
        </small>
      </p>

      {requests && requests.length > 0 ? (
        <details open={showRequests} style={{ marginBottom: "1rem" }}>
          <summary>предложения героинь от читательниц ({requests.length})</summary>
          <ul style={{ listStyle: "none", paddingLeft: 0 }}>
            {requests.map((r) => (
              <li
                key={r.id}
                style={{ borderTop: "1px solid var(--divider)", paddingTop: "0.5rem" }}
              >
                <b>{r.heroine_name}</b>
                {r.profession ? ` · ${r.profession}` : ""}
                {r.country ? ` · ${r.country}` : ""}
                {r.age ? ` · ${r.age}` : ""}
                {r.obstacle ? ` · ${r.obstacle}` : ""}
                {r.author ? ` · предложила ${r.author.display_name}` : ""}
                {r.note ? <p style={{ margin: "0.2rem 0", color: "var(--muted)" }}>{r.note}</p> : null}
                <button type="button" onClick={() => takeRequest(r)}>
                  взяться за эту работу
                </button>
              </li>
            ))}
          </ul>
        </details>
      ) : null}

      {activeRequest ? (
        <p role="status" style={{ border: "1px solid var(--border)", padding: "0.5rem" }}>
          пишете по заявке читательницы: {activeRequest.heroine_name}. при публикации
          авторка идеи получит уведомление, данные можно менять
          <button
            type="button"
            style={{ marginLeft: "0.5rem" }}
            onClick={() => setActiveRequest(null)}
          >
            писать свою
          </button>
        </p>
      ) : null}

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
        <legend>фотографии (до трёх, необязательно)</legend>
        <label style={{ display: "block" }}>
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple
            onChange={(e) => {
              const picked = Array.from(e.target.files ?? []);
              setPhotos((prev) => [...prev, ...picked].slice(0, 3));
              e.target.value = "";
            }}
          />{" "}
          <small style={{ color: "var(--muted)" }}>
            jpg/png/webp, до 5 МБ — появятся после текста истории
          </small>
        </label>
        {photos.length > 0 ? (
          <p>
            {photos.map((f, i) => (
              <span key={`${f.name}-${i}`} style={{ whiteSpace: "nowrap" }}>
                <button
                  type="button"
                  onClick={() => setPhotos((prev) => prev.filter((_, j) => j !== i))}
                  aria-label={`убрать фото ${f.name}`}
                  title="убрать фото"
                >
                  ×
                </button>
                {f.name}
              </span>
            ))}
          </p>
        ) : null}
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

      <details id="formula" style={{ marginTop: "1.5rem" }}>
        <summary>формула истории — если нет идей по содержанию</summary>
        <ol style={{ lineHeight: 1.8 }}>
          <li>
            <b>вопрос к читательнице</b> — начните с обращения: «тебе кажется,
            что начинать поздно?» — вопроса, который мог бы задать кто-то из
            наших читательниц
          </li>
          <li>
            <b>знакомство с героиней</b> — ответьте на вопрос представлением:
            «познакомься: нина, ей 52, и она только что…»
          </li>
          <li>
            <b>история героини</b> — жизнь до сомнения (не обязательно её
            собственного — достаточно факта, из-за которого читательница может
            сомневаться, например возраста), затем путь и результат
          </li>
          <li>
            <b>вывод-обращение</b> — вернитесь к читательнице: «если нина
            смогла, то и ты не первая — и не последняя»
          </li>
        </ol>
      </details>

      <p>
        <Link href="/">← на главную</Link>
      </p>
    </main>
  );
}
