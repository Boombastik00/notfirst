"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

// блок управления паролем в профиле: установить (для вошедших
// через google) или сменить существующий
export default function PasswordSection() {
  const [hasPassword, setHasPassword] = useState<boolean | null>(null);
  const [email, setEmail] = useState<string | null>(null);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [next2, setNext2] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ has_password: boolean; email: string | null }>("/api/v1/auth/password/status")
      .then((d) => {
        setHasPassword(d.has_password);
        setEmail(d.email);
      })
      .catch(() => setHasPassword(null));
  }, []);

  async function save() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/api/v1/auth/password", {
        method: "PUT",
        body: JSON.stringify({
          new_password: next,
          current_password: current.trim() ? current : null,
        }),
      });
      setNotice("пароль сохранён");
      setCurrent("");
      setNext("");
      setNext2("");
      setHasPassword(true);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (hasPassword === null) return null;

  const match = next.length > 0 && next === next2;
  const canSave = !busy && match && (hasPassword ? current.length > 0 : true);

  return (
    <details>
      <summary>
        {hasPassword ? "сменить пароль" : "установить пароль"}
        {hasPassword ? "" : " (вход по почте)"}
      </summary>
      {notice ? <p role="status">{notice}</p> : null}
      {error ? <p style={{ color: "var(--error)" }}>{error}</p> : null}

      {hasPassword ? (
        <label style={{ display: "block" }}>
          текущий пароль:{" "}
          <input
            type="password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            maxLength={128}
            autoComplete="current-password"
          />
        </label>
      ) : (
        <p style={{ color: "var(--muted)" }}>
          вы вошли через google. установите пароль — и сможете входить также по почте{" "}
          {email ?? ""}
        </p>
      )}

      <label style={{ display: "block" }}>
        новый пароль:{" "}
        <input
          type="password"
          value={next}
          onChange={(e) => setNext(e.target.value)}
          maxLength={128}
          minLength={8}
          autoComplete="new-password"
        />
      </label>
      <label style={{ display: "block" }}>
        повторите новый пароль:{" "}
        <input
          type="password"
          value={next2}
          onChange={(e) => setNext2(e.target.value)}
          maxLength={128}
          autoComplete="new-password"
        />
      </label>
      {next2 && !match ? <p>пароли не совпадают</p> : null}

      <p>
        <button type="button" disabled={!canSave} onClick={save}>
          {busy ? "сохраняем…" : "сохранить пароль"}
        </button>
      </p>
    </details>
  );
}
