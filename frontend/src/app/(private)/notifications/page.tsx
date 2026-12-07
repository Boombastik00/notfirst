"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

import Avatar from "@/components/Avatar";
import { apiFetch } from "@/lib/api";

// локальная настройка всплывающих: браузер спросит сам в первый раз
const POPUP_SETTING_KEY = "nf-popup-notifications";
// включены ли шторки web push (работают даже при закрытом сайте)
const PUSH_SETTING_KEY = "nf-push-notifications";
const POLL_SECONDS = 30;

interface NotificationItem {
  id: number;
  kind: string;
  actor_avatar: string | null;
  payload: {
    slug?: string;
    title?: string;
    badge?: string;
    label?: string;
    actor_name?: string;
    actor_id?: string;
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
    case "story_thanks":
      return {
        text: `${p.actor_name ?? "пользовательница"} сказала спасибо за историю «${p.title ?? ""}»`,
        href: p.slug ? `/stories/${p.slug}` : null,
      };
    case "new_subscriber":
      return {
        text: `${p.actor_name ?? ""} подписалась на вас`,
        href: p.actor_id ? `/u/${p.actor_id}` : null,
      };
    case "new_from_subscription":
      return {
        text: `новая история от авторки, на которую вы подписаны: «${p.title ?? ""}»`,
        href: p.slug ? `/stories/${p.slug}` : null,
      };
    case "idea_published":
      return {
        text: `по вашей заявке опубликовали историю «${p.title ?? ""}» — спасибо за идею!`,
        href: p.slug ? `/stories/${p.slug}` : null,
      };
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
  const [permission, setPermission] = useState<string>("default");
  const [popups, setPopups] = useState(false);
  const [pushOn, setPushOn] = useState(false);
  const [pushSupported, setPushSupported] = useState(true);
  const [pushBusy, setPushBusy] = useState(false);
  // последний увиденный идентификатор: всё что выше — всплывает
  const lastSeenId = useRef<number | null>(null);

  useEffect(() => {
    // настройка всплывающих из прошлых визитов
    setPopups(localStorage.getItem(POPUP_SETTING_KEY) === "on");
    // web push требует service worker и безопасный контекст
    const sw = typeof navigator !== "undefined" && "serviceWorker" in navigator;
    const pm = typeof window !== "undefined" && "PushManager" in window;
    setPushSupported(Boolean(sw && pm));
    if (sw && pm) setPushOn(localStorage.getItem(PUSH_SETTING_KEY) === "on");
    if (typeof Notification !== "undefined") {
      setPermission(Notification.permission);
    }
  }, []);

  async function load(silent = false): Promise<NotificationItem[]> {
    try {
      const data = await apiFetch<{ items: NotificationItem[]; unread: number }>(
        "/api/v1/notifications",
      );
      setItems(data.items);
      setUnread(data.unread);
      return data.items;
    } catch (e) {
      if (!silent) setError((e as Error).message);
      return [];
    }
  }

  useEffect(() => {
    load().then((loaded) => {
      // запоминаем что уже видели: новые события посыплются при поллинге
      lastSeenId.current = loaded.reduce((acc, i) => Math.max(acc, i.id), 0);
    });
  }, []);

  useEffect(() => {
    // пока страница открыта: раз в полминуты проверяем новые события
    const timer = setInterval(async () => {
      const fresh = await load(true);
      const prev = lastSeenId.current ?? 0;
      const arrived = fresh.filter((i) => i.id > prev);
      if (arrived.length > 0) {
        lastSeenId.current = fresh.reduce((acc, i) => Math.max(acc, i.id), 0);
        // всплываем только если разрешено и включено
        const on = localStorage.getItem(POPUP_SETTING_KEY) === "on";
        if (
          on &&
          typeof Notification !== "undefined" &&
          Notification.permission === "granted"
        ) {
          for (const item of arrived) {
            const { text } = describe(item);
            try {
              new Notification("не первая", { body: text, tag: `nf-${item.id}` });
            } catch {
              // браузер может отказать в показе, журнал всё равно актуален
            }
          }
        }
      }
    }, POLL_SECONDS * 1000);
    return () => clearInterval(timer);
  }, []);

  async function askPermission() {
    if (typeof Notification === "undefined") {
      setError("ваш браузер не умеет показывать уведомления");
      return;
    }
    const result = await Notification.requestPermission();
    setPermission(result);
    if (result === "granted") {
      localStorage.setItem(POPUP_SETTING_KEY, "on");
      setPopups(true);
      setNotice("уведомления будут всплывать");
      try {
        new Notification("не первая", { body: "теперь новые события будут всплывать" });
      } catch {
        // показ не критичен
      }
    } else {
      setNotice("хорошо, события будут ждать вас на этой странице");
    }
  }

  function togglePopups() {
    if (popups) {
      localStorage.setItem(POPUP_SETTING_KEY, "off");
      setPopups(false);
      setNotice("всплывающие отключены, события по-прежнему копятся здесь");
      return;
    }
    if (typeof Notification !== "undefined" && Notification.permission === "granted") {
      localStorage.setItem(POPUP_SETTING_KEY, "on");
      setPopups(true);
      setNotice("всплывающие включены");
    } else {
      // разрешение ещё не спрашивали или запретили: спрашиваем заново
      askPermission();
    }
  }

  async function enablePush() {
    setError(null);
    setNotice(null);
    setPushBusy(true);
    try {
      await enablePushInner();
    } finally {
      setPushBusy(false);
    }
  }

  async function enablePushInner() {
    if (typeof Notification === "undefined" || !("serviceWorker" in navigator)) {
      setError("ваш браузер не умеет показывать уведомления");
      return;
    }
    // уже заблокировано: заново спросить нельзя, подсказываем где включить
    if (Notification.permission === "denied") {
      setNotice(
        "уведомления заблокированы для этого сайта: откройте настройки сайта " +
          "(значок настроек слева от адресной строки) → уведомления → разрешить, " +
          "затем нажмите кнопку ещё раз",
      );
      return;
    }
    // браузер может молча не показать запрос (например если его уже закрывали):
    // ждём ответа максимум 12 секунд и подсказываем что делать
    setNotice("спрашиваем браузер разрешение…");
    let permission: string;
    try {
      permission = await Promise.race([
        Notification.requestPermission(),
        new Promise<never>((_, reject) => {
          setTimeout(() => reject(new Error("тишина")), 12000);
        }),
      ]);
    } catch {
      setNotice(
        "браузер не показал запрос разрешения (возможно, его закрывали раньше). " +
          "откройте настройки сайта слева от адресной строки → уведомления → разрешить " +
          "и нажмите кнопку ещё раз",
      );
      return;
    }
    if (permission !== "granted") {
      setNotice("браузер не разрешил уведомления: шторки не включились");
      return;
    }
    try {
      // service worker живёт в public/sw.js и переживает закрытие сайта
      const registration = await navigator.serviceWorker.register("/sw.js");
      await navigator.serviceWorker.ready;
      const { public_key: publicKey } = await apiFetch<{ public_key: string }>(
        "/api/v1/notifications/push/key",
      );
      if (!publicKey) {
        setNotice("шторки пока не настроены на сервере");
        return;
      }
      // ключ приходит hex-строкой, браузеру нужен буфер
      const bytes = Uint8Array.from(publicKey.match(/.{2}/g)!.map((b) => parseInt(b, 16)));
      const subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: bytes,
      });
      const subJson = subscription.toJSON();
      await apiFetch("/api/v1/notifications/push/subscribe", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          endpoint: subJson.endpoint,
          keys: subJson.keys ?? {},
        }),
      });
      localStorage.setItem(PUSH_SETTING_KEY, "on");
      setPushOn(true);
      setNotice("готово: события будут приходить шторкой, даже если сайт закрыт");
    } catch (e) {
      // приватный режим chrome и другие капризы браузера попадают сюда
      setError(
        "не получилось включить шторки: " +
          (e instanceof Error ? e.message : String(e)) +
          ". если вы в приватном окне — откройте обычное",
      );
    }
  }

  async function disablePush() {
    try {
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.getSubscription();
      if (subscription) {
        await apiFetch("/api/v1/notifications/push/subscribe", {
          method: "DELETE",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            endpoint: subscription.endpoint,
            keys: {},
          }),
        });
        await subscription.unsubscribe();
      }
      localStorage.setItem(PUSH_SETTING_KEY, "off");
      setPushOn(false);
      setNotice("шторки отключены, события ждут на этой странице");
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function readOne(id: number) {
    try {
      await apiFetch(`/api/v1/notifications/${id}/read`, { method: "POST" });
      await load(true);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function readAll() {
    try {
      await apiFetch("/api/v1/notifications/read-all", { method: "POST" });
      setNotice("все события отмечены прочитанными");
      await load(true);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function clearAll() {
    try {
      await apiFetch("/api/v1/notifications", { method: "DELETE" });
      setNotice("журнал очищен, новые события появятся как обычно");
      lastSeenId.current = 0;
      await load(true);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <main>
      <h1>уведомления</h1>

      {permission === "default" ? (
        <p style={{ border: "1px solid var(--border)", padding: "0.5rem" }}>
          разрешить платформе присылать вам уведомления? события будут всплывать на
          экране, пока сайт открыт
          <button type="button" onClick={askPermission} style={{ marginLeft: "0.5rem" }}>
            разрешить
          </button>
        </p>
      ) : null}
      {permission === "denied" ? (
        <p>
          всплывающие отключены в настройках браузера: события ждут на этой странице
        </p>
      ) : null}

      <p>
        {pushSupported ? (
          <>
            <button
              type="button"
              onClick={pushOn ? disablePush : enablePush}
              disabled={pushBusy}
            >
              {pushBusy
                ? "включаем шторки…"
                : `шторки на телефоне: ${pushOn ? "вкл" : "выкл"}`}
            </button>{" "}
          </>
        ) : null}
        <button type="button" onClick={togglePopups}>
          всплывающие: {popups ? "вкл" : "выкл"}
        </button>{" "}
        <button type="button" onClick={readAll} disabled={unread === 0}>
          прочитать все
        </button>{" "}
        <button type="button" onClick={clearAll} disabled={!items?.length}>
          очистить все
        </button>
      </p>
      {pushSupported ? (
        <p>
          «шторки на телефоне» — события приходят уведомлением в шторку, даже когда
          сайт закрыт
        </p>
      ) : null}
      <p>{unread > 0 ? `новых событий: ${unread}` : "новых событий нет"}</p>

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
              borderTop: "1px solid var(--divider)",
              paddingTop: "0.5rem",
              fontWeight: item.read_at ? "normal" : "bold",
            }}
          >
            <p style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
              {item.actor_avatar ? (
                <Avatar url={item.actor_avatar} name={item.payload?.actor_name ?? ""} size="small" />
              ) : null}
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
