"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { apiFetch } from "@/lib/api";

interface NotificationItem {
  id: number;
  kind: string;
  payload: {
    slug?: string;
    title?: string;
    badge?: string;
    label?: string;
    actor_name?: string;
  } | null;
  created_at: string;
  read_at: string | null;
}

// как выглядит строка события: текст и куда ведёт клик
function describe(item: NotificationItem): { text: string; href: string | null } {
  const p = item.payload ?? {};
  switch (item.kind) {
    case "story_published":
      return {
        text: `ваша история «${p.title ?? ""}» опубликована`,
        href: p.slug ? `/stories/${p.slug}` : null,
      };
    case "story_rejected":
      return {
        text: `история «${p.title ?? ""}» не прошла модерацию`,
        href: null,
      };
    case "badge_granted":
      return {
        text: `вам выдали префикс «${p.label ?? p.badge ?? ""}»`,
        href: null,
      };
    case "story_favorited":
      return {
        text: `${p.actor_name ?? "пользовательница"} сохранила вашу историю «${p.title ?? ""}»`,
        href: p.slug ? `/stories/${p.slug}` : null,
      };
    case "new_subscriber":
      return { text: `${p.actor_name ?? ""} подписалась на вас`, href: null };
    case "comment_reply":
      return {
        text: `${p.actor_name ?? ""} ответила на ваш комментарий`,
        href: p.slug ? `/stories/${p.slug}` : null,
      };
    case "comment_liked":
      return {
        text: `${p.actor_name ?? ""} отметила ваш комментарий`,
        href: p.slug ? `/stories/${p.slug}` : null,
      };
    default:
      return { text: item.kind, href: null };
  }
}

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[] | null>(null);
  const [unread, setUnread] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function reload() {
    try {
      const data = await apiFetch<{ items: NotificationItem[]; unread: number }>(
        "/api/v1/notifications",
      );
      setItems(data.items);
      setUnread(data.unread);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    reload();
  }, []);

  async function readOne(id: number) {
    try {
      await apiFetch(`/api/v1/notifications/${id}/read`, { method: "POST" });
      await reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function readAll() {
    try {
      await apiFetch("/api/v1/notifications/read-all", { method: "POST" });
      setNotice("все события отмечены прочитанными");
      await reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <main>
      <h1>уведомления</h1>
      <p>
        {unread > 0 ? (
          <>
            новых событий: {unread}{" "}
            <button type="button" onClick={readAll}>
              прочитать все
            </button>
          </>
        ) : (
          "новых событий нет"
        )}
      </p>

      {notice ? <p role="status">{notice}</p> : null}
      {error ? <p>{error}</p> : null}
      {items === null && !error ? <p>загружаем…</p> : null}

      {items !== null && items.length === 0 ? (
        <p>здесь появятся события: судьба ваших историй, префиксы, активность вокруг вас</p>
      ) : null}

      {items?.map((item) => {
        const { text, href } = describe(item);
        return (
          <article
            key={item.id}
            style={{
              borderTop: "1px solid #ddd",
              paddingTop: "0.5rem",
              fontWeight: item.read_at ? "normal" : "bold",
            }}
          >
            <p>
              {href ? <Link href={href}>{text}</Link> : text}
            </p>
            <p>
              {new Date(item.created_at).toLocaleString("ru-RU")}
              {item.read_at ? null : (
                <>
                  {" "}
                  <button type="button" onClick={() => readOne(item.id)}>
                    прочитано
                  </button>
                </>
              )}
            </p>
          </article>
        );
      })}

      <p>
        <Link href="/">← на главную</Link>
      </p>
    </main>
  );
}
