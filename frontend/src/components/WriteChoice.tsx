"use client";

import { useState } from "react";
import Link from "next/link";

import HeroineRequestForm from "@/components/HeroineRequestForm";
import WriteForm from "@/components/WriteForm";

// экран «истории» для пользовательниц без префикса писательницы:
// предложить свою историю или героиню для будущих историй
export default function WriteChoice() {
  const [mode, setMode] = useState<"choice" | "story" | "heroine">("choice");

  if (mode === "story") {
    return <WriteForm withAuthorNote={true} />;
  }
  if (mode === "heroine") {
    return <HeroineRequestForm />;
  }

  return (
    <main>
      <h1>истории</h1>
      <p>хотите поделиться чем-то своим или предложить героиню?</p>

      <p>
        <button type="button" onClick={() => setMode("story")}>
          предложить историю
        </button>
      </p>
      <p>
        <button type="button" onClick={() => setMode("heroine")}>
          предложить героиню
        </button>
      </p>

      <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>
        если ваши 3+ истории одобрят, вы можете обратиться к создательнице в{" "}
        <Link href="/legal/contacts">контактах</Link>, чтобы получить префикс
        писательницы
      </p>

      <p>
        <Link href="/">← на главную</Link>
      </p>
    </main>
  );
}
