"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

export default function RegisterPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [name, setName] = useState("");
  const [agreedTerms, setAgreedTerms] = useState(false);
  const [agreedPd, setAgreedPd] = useState(false);
  const [confirmedAge, setConfirmedAge] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const passwordsMatch = password === password2 && password.length > 0;
  const allAgreed = agreedTerms && agreedPd && confirmedAge;
  const canSubmit = !busy && allAgreed && passwordsMatch && email.includes("@");

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const resp = await fetch("/api/v1/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          password,
          display_name: name.trim() || null,
          accept_terms: agreedTerms,
          accept_pd: agreedPd,
          accept_age: confirmedAge,
        }),
      });
      if (!resp.ok) {
        const body = await resp.json().catch(() => null);
        throw new Error(body?.detail ?? "не получилось зарегистрироваться");
      }
      // после регистрации — на анкету
      router.push("/onboarding");
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <h1>регистрация</h1>
      <p>почта и пароль — достаточно, чтобы завести аккаунт</p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (canSubmit) void submit();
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
            placeholder="you@example.com"
            autoComplete="email"
          />
        </label>

        <label style={{ display: "block" }}>
          пароль:{" "}
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            minLength={8}
            maxLength={128}
            required
            placeholder="минимум 8 символов"
            autoComplete="new-password"
          />
        </label>

        <label style={{ display: "block" }}>
          повторите пароль:{" "}
          <input
            type="password"
            value={password2}
            onChange={(e) => setPassword2(e.target.value)}
            maxLength={128}
            required
            autoComplete="new-password"
          />
        </label>
        {password2 && !passwordsMatch ? <p>пароли не совпадают</p> : null}

        <label style={{ display: "block" }}>
          как вас звать (необязательно):{" "}
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={100}
            placeholder="ник, который увидят другие"
          />
        </label>

        <fieldset>
          <legend>подтверждения</legend>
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
            (email, имя, данные профиля и истории)
          </label>
          <label style={{ display: "block" }}>
            <input
              type="checkbox"
              checked={confirmedAge}
              onChange={(e) => setConfirmedAge(e.target.checked)}
            />{" "}
            мне есть 18 лет
          </label>
        </fieldset>

        {error ? <p style={{ color: "var(--error)" }}>{error}</p> : null}

        <button type="submit" disabled={!canSubmit}>
          {busy ? "регистрируем…" : "зарегистрироваться"}
        </button>
      </form>

      <p>
        уже есть аккаунт? <Link href="/login">войти</Link>
      </p>
      <p>
        <Link href="/">← на главную</Link>
      </p>
    </main>
  );
}
