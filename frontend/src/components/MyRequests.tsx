"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { apiFetch } from "@/lib/api";

interface RequestItem {
  id: string;
  heroine_name: string;
  status: string;
  story: { slug: string; title: string } | null;
}

// свёрнутый блок в профиле: мои заявки на героинь
// по написанным — ссылка на вышедшую историю
export default function MyRequests() {
  const [items, setItems] = useState<RequestItem[] | null>(null);

  useEffect(() => {
    apiFetch<RequestItem[]>("/api/v1/story-requests/mine")
      .then(setItems)
      .catch(() => setItems([]));
  }, []);

  if (items === null || items.length === 0) return null;

  const open = items.filter((r) => r.status === "open").length;
  const written = items.filter((r) => r.status === "written").length;

  return (
    <details>
      <summary>
        мои идеи для историй ({items.length}
        {open > 0 ? `, открыто: ${open}` : ""}
        {written > 0 ? `, написано: ${written}` : ""})
      </summary>
      <ul style={{ listStyle: "none", paddingLeft: 0 }}>
        {items.map((r) => (
          <li
            key={r.id}
            style={{ borderTop: "1px solid var(--divider)", paddingTop: "0.5rem" }}
          >
            {r.story ? (
              <>
                <Link href={`/stories/${r.story.slug}`}>{r.story.title}</Link>{" "}
                — история по вашей идее про {r.heroine_name}
              </>
            ) : (
              <>
                {r.heroine_name} —{" "}
                <span style={{ color: "var(--muted)" }}>
                  ждёт писательницу
                </span>
              </>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}
