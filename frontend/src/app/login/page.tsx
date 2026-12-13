"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

// старт входа всегда на том же хосте что и возврат из google иначе
// сессионная cookie с state не доедет до коллбека (127.0.0.1 и localhost — разные хосты)
const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // блок согласий показывается только перед входом через google
  const [googleFlow, setGoogleFlow] = useState(false);
  const [agreedTerms, setAgreedTerms] = useState(false);
  const [agreedPd, setAgreedPd] = useState(false);
  const [confirmedAge, setConfirmedAge] = useState(false);
  const allAgreed = agreedTerms && agreedPd && confirmedAge;

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const resp = await fetch("/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!resp.ok) {
        const body = await resp.json().catch(() => null);
        throw new Error(body?.detail ?? "не удалось войти");
      }
      router.push("/");
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (googleFlow) {
    return (
      <main>
        <h1>согласия для входа через google</h1>

        <label style={{ display: "block" }}>
          <input
            type="checkbox"
            checked={agreedTerms}
            onChange={(e) => setAgreedTerms(e.target.checked)}
          />{" "}
          я принимаю{" "}
          <Link href="/legal/terms">пользовательское соглашение</Link> и{" "}
          <Link href="/legal/community-rules">правила сообщества</Link>
        </label>

        <label style={{ display: "block" }}>
          <input
            type="checkbox"
            checked={agreedPd}
            onChange={(e) => setAgreedPd(e.target.checked)}
          />{" "}
          я даю{" "}
          <Link href="/legal/privacy">согласие на обработку персональных данных</Link>{" "}
          (id аккаунта, email, имя и изображение профиля)
        </label>

        <label style={{ display: "block" }}>
          <input
            type="checkbox"
            checked={confirmedAge}
            onChange={(e) => setConfirmedAge(e.target.checked)}
          />{" "}
          мне есть 18 лет
        </label>

        <div>
          {allAgreed ? (
            <a href={`${SITE_URL}/api/v1/auth/google/start?consent=2026-11-24`}>
              согласна, продолжить вход
            </a>
          ) : (
            <span>отметьте все пункты чтобы продолжить</span>
          )}
        </div>

        <p>
          <button type="button" onClick={() => setGoogleFlow(false)}>
            назад
          </button>
        </p>
      </main>
    );
  }

  return (
    <main>
      <h1>вход</h1>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!busy) void submit();
        }}
      >
        <label style={{ display: "block" }}>
          почта:{" "}
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            maxLength={320}
            required
            autoComplete="email"
          />
        </label>
        <label style={{ display: "block" }}>
          пароль:{" "}
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            maxLength={128}
            required
            autoComplete="current-password"
          />
        </label>

        {/* автоматического восстановления пока нет: честно говорим куда писать */}
        <p style={{ fontSize: "0.85rem", color: "var(--muted)" }}>
          забыли пароль? напишите на{" "}
          <a href="mailto:cyyy3710@gmail.com">cyyy3710@gmail.com</a> — поможем вручную
        </p>

        {error ? <p style={{ color: "var(--error)" }}>{error}</p> : null}

        <button type="submit" disabled={busy}>
          {busy ? "входим…" : "войти"}
        </button>
      </form>

      <p>
        нет аккаунта? <Link href="/register">зарегистрироваться</Link>
      </p>

      <p>
        <small>или войти через google:</small>{" "}
        <button type="button" onClick={() => setGoogleFlow(true)}>
          продолжить с google
        </button>
      </p>

      <p>
        <Link href="/">← на главную</Link>
      </p>
    </main>
  );
}
