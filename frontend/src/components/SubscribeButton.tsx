"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { apiFetch } from "@/lib/api";

// подписка на авторку: тихая, без счётчиков, просто истории в ленте
export default function SubscribeButton({
  authorId,
  initialSubscribed,
  canSubscribe,
}: {
  authorId: string;
  initialSubscribed: boolean;
  canSubscribe: boolean;
}) {
  const router = useRouter();
  const [subscribed, setSubscribed] = useState(initialSubscribed);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!canSubscribe) {
    // гостью приглашаем войти: подписки хранятся в аккаунте
    return <span>войдите чтобы подписаться на авторку</span>;
  }

  async function toggle() {
    setBusy(true);
    setError(null);
    try {
      if (subscribed) {
        await apiFetch(`/api/v1/subscriptions/${authorId}`, { method: "DELETE" });
        setSubscribed(false);
      } else {
        await apiFetch(`/api/v1/subscriptions/${authorId}`, {
          method: "PUT",
          body: JSON.stringify({}),
        });
        setSubscribed(true);
      }
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <span>
      <button type="button" disabled={busy} onClick={toggle}>
        {subscribed ? "вы подписаны ✓" : "подписаться"}
      </button>
      {error ? <span> {error}</span> : null}
    </span>
  );
}
