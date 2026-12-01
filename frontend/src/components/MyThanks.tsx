"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { apiFetch } from "@/lib/api";

interface ThankedStory {
  slug: string;
  title: string;
  woman_name: string;
  is_anonymous: boolean;
  country: string | null;
  profession: string | null;
  thanks: number;
}

// приватный блок в профиле: какие мои истории благодарили
// цифры не публичны — видит только сама авторка
export default function MyThanks() {
  const [data, setData] = useState<{ items: ThankedStory[]; thanks_count: number } | null>(null);

  useEffect(() => {
    apiFetch<{ items: ThankedStory[]; thanks_count: number }>("/api/v1/profile/thanks")
      .then(setData)
      .catch(() => setData({ items: [], thanks_count: 0 }));
  }, []);

  if (data === null) return null;
  if (data.items.length === 0) return null;

  return (
    <details>
      <summary>спасибо моим историям ({data.thanks_count})</summary>
      <p style={{ fontSize: "0.9rem", color: "var(--muted)" }}>
        эти цифры видите только вы — мы не показываем счётчики популярности
      </p>
      <ul style={{ listStyle: "none", paddingLeft: 0 }}>
        {data.items
          .filter((s) => s.thanks > 0)
          .map((s) => (
            <li key={s.slug} style={{ borderTop: "1px solid var(--divider)", paddingTop: "0.5rem" }}>
              <Link href={`/stories/${s.slug}`}>{s.title}</Link>
              {s.is_anonymous ? " · имя скрыто" : ` · ${s.woman_name}`}
              {s.country ? ` · ${s.country}` : ""}
              {s.profession ? ` · ${s.profession}` : ""} · спасибо: {s.thanks}
            </li>
          ))}
      </ul>
    </details>
  );
}
