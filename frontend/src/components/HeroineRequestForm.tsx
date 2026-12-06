"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import SearchSelect from "@/components/SearchSelect";
import { apiFetch, type TagInfo } from "@/lib/api";

// заявка на героиню: имя, профессия, возраст, страна и сомнение по желанию
export default function HeroineRequestForm() {
  const [name, setName] = useState("");
  const [note, setNote] = useState("");
  const [professionId, setProfessionId] = useState<number | null>(null);
  const [ageId, setAgeId] = useState<number | null>(null);
  const [countryId, setCountryId] = useState<number | null>(null);
  const [obstacleId, setObstacleId] = useState<number | null>(null);
  const [professions, setProfessions] = useState<TagInfo[]>([]);
  const [ages, setAges] = useState<TagInfo[]>([]);
  const [countries, setCountries] = useState<TagInfo[]>([]);
  const [obstacles, setObstacles] = useState<TagInfo[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    for (const [group, setter] of [
      ["professions", setProfessions],
      ["age_categories", setAges],
      ["countries", setCountries],
    ] as const) {
      apiFetch<TagInfo[]>(`/api/v1/tags?group=${group}`)
        .then(setter)
        .catch(() => setter([]));
    }
    apiFetch<TagInfo[]>("/api/v1/tags?group=obstacles")
      .then((all) => {
        const byId = new Map(all.map((t) => [t.id, t]));
        setObstacles(
          all
            .filter((t) => t.parent_id !== null)
            .map((t) => ({
              ...t,
              name_ru: `${t.name_ru} — ${byId.get(t.parent_id!)?.name_ru ?? ""}`,
            })),
        );
      })
      .catch(() => setObstacles([]));
  }, []);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await apiFetch("/api/v1/story-requests", {
        method: "POST",
        body: JSON.stringify({
          heroine_name: name.trim(),
          profession_tag_id: professionId,
          age_tag_id: ageId,
          country_tag_id: countryId,
          obstacle_tag_id: obstacleId,
          note: note.trim() || null,
        }),
      });
      setDone(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <main>
        <h1>заявка отправлена</h1>
        <p>
          спасибо! писательницы увидят вашу героиню в списке заявок. когда
          история по ней выйдет — вы получите уведомление
        </p>
        <p>
          <Link href="/profile">мои заявки — в профиле</Link>
        </p>
        <p>
          <Link href="/">← на главную</Link>
        </p>
      </main>
    );
  }

  return (
    <main>
      <h1>предложить героиню</h1>
      <p>расскажите, чью историю хотите прочитать на платформе</p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim()) void submit();
        }}
      >
        <label style={{ display: "block" }}>
          имя героини:{" "}
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={200}
            required
            placeholder="например: мария кюри"
          />
        </label>

        <SearchSelect
          label="профессия"
          value={professionId}
          onChange={setProfessionId}
          options={professions}
          placeholder="по желанию"
        />
        <SearchSelect
          label="страна"
          value={countryId}
          onChange={setCountryId}
          options={countries}
          placeholder="по желанию"
        />
        <label style={{ display: "block" }}>
          возрастная категория:{" "}
          <select
            value={ageId ?? ""}
            onChange={(e) => setAgeId(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">по желанию</option>
            {ages.map((tag) => (
              <option key={tag.id} value={tag.id}>
                {tag.name_ru}
              </option>
            ))}
          </select>
        </label>
        <SearchSelect
          label="сомнение, из-за которого читательницы могут узнавать себя"
          value={obstacleId}
          onChange={setObstacleId}
          options={obstacles}
          placeholder="по желанию"
        />

        <label style={{ display: "block" }}>
          пара слов о героине (необязательно):{" "}
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            maxLength={1000}
            rows={3}
            placeholder="почему её история важна для вас"
          />
        </label>

        {error ? <p style={{ color: "var(--error)" }}>{error}</p> : null}

        <button type="submit" disabled={busy || !name.trim()}>
          {busy ? "отправляем…" : "отправить заявку"}
        </button>
      </form>

      <p>
        <Link href="/write">← назад</Link>
      </p>
    </main>
  );
}
