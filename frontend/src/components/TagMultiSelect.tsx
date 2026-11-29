"use client";

import { useState } from "react";

import type { TagInfo } from "@/lib/api";

// выбор нескольких тегов: поиск + чекбоксы в прокручиваемом списке
export default function TagMultiSelect({
  label,
  options,
  selected,
  onChange,
  placeholder,
}: {
  label: string;
  options: TagInfo[];
  selected: number[];
  onChange: (ids: number[]) => void;
  placeholder: string;
}) {
  const [query, setQuery] = useState("");

  const q = query.trim().toLowerCase();
  const visible = q
    ? options.filter((t) => t.name_ru.toLowerCase().includes(q))
    : options;

  function toggle(id: number) {
    onChange(selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id]);
  }

  return (
    <fieldset>
      <legend>{label}</legend>
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder={placeholder}
        aria-label={`${label}: поиск`}
      />
      <div style={{ maxHeight: "10rem", overflowY: "auto", margin: "0.3rem 0" }}>
        {visible.map((tag) => (
          <label key={tag.id} style={{ display: "block" }}>
            <input
              type="checkbox"
              checked={selected.includes(tag.id)}
              onChange={() => toggle(tag.id)}
            />{" "}
            {tag.name_ru}
          </label>
        ))}
        {visible.length === 0 ? <p>ничего не найдено</p> : null}
      </div>
      {selected.length > 0 ? <p>выбрано: {selected.length}</p> : null}
    </fieldset>
  );
}
