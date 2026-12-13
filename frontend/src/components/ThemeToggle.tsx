"use client";

import { useEffect, useState } from "react";

// переключатель темы: класс на html + память выбора в localStorage
// до монтирования показываем нейтральную подпись — сервер не знает тему заранее
export default function ThemeToggle() {
  const [dark, setDark] = useState<boolean | null>(null);

  useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
  }, []);

  const toggle = () => {
    const next = !(dark ?? false);
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("nf-theme", next ? "dark" : "light");
    } catch {
      // приватный режим — просто переключаем без запоминания
    }
  };

  return (
    <button
      type="button"
      onClick={toggle}
      title="переключить тему"
      aria-label="переключить тему"
      style={{ border: "none", background: "none", cursor: "pointer", padding: 0 }}
    >
      {/* показываем текущую тему, а не куда переключим: пользовательница видит где она */}
      {dark === null ? "тема" : dark ? "тема: тёмная" : "тема: светлая"}
    </button>
  );
}
