"use client";

import { useState } from "react";
import Link from "next/link";

// приватное «спасибо» за историю: без счётчиков, авторка узнает в уведомлениях
// повторное нажатие безвредно — спасибо уже доставлено
export default function ThankButton({
  slug,
  initial,
  canThank,
}: {
  slug: string;
  initial: boolean;
  canThank: boolean;
}) {
  const [thanked, setThanked] = useState(initial);
  const [busy, setBusy] = useState(false);

  if (!canThank) {
    return (
      <small>
        <Link href="/login">войти</Link>, чтобы сказать спасибо
      </small>
    );
  }

  async function thank() {
    if (thanked || busy) return;
    setBusy(true);
    try {
      const resp = await fetch(`/api/v1/stories/${slug}/thanks`, { method: "PUT" });
      if (resp.ok) setThanked(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      type="button"
      onClick={thank}
      disabled={busy || thanked}
      aria-pressed={thanked}
      title={thanked ? "спасибо уже отправлено" : "поблагодарить авторку"}
    >
      {thanked ? "спасибо отправлено ♥" : "сказать спасибо ♥"}
    </button>
  );
}
