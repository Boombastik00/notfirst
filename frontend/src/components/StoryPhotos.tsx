"use client";

import { useState } from "react";

// фотографии истории: маленькие превью, клик — побольше
// модераторка (staff) может убрать фотографию
export default function StoryPhotos({
  slug,
  storyId,
  photos,
  isStaff,
}: {
  slug: string;
  storyId: string;
  photos: string[];
  isStaff: boolean;
}) {
  const [items, setItems] = useState(photos);
  const [lightbox, setLightbox] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const remove = async (position: number) => {
    if (!window.confirm("убрать эту фотографию из истории?")) return;
    try {
      const resp = await fetch(
        `/api/v1/moderation/${storyId}/photos/${position}`,
        { method: "DELETE" }
      );
      if (!resp.ok && resp.status !== 204) {
        setError("не получилось удалить фотографию");
        return;
      }
      setItems((prev) => prev.filter((_, i) => i !== position));
    } catch {
      setError("не получилось удалить фотографию");
    }
  };

  if (items.length === 0) return null;

  return (
    <section>
      <h2>фотографии истории</h2>
      <p style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
        {items.map((url, i) => (
          <span key={url} style={{ position: "relative" }}>
            <button
              type="button"
              onClick={() => setLightbox(url)}
              aria-label={`открыть фотографию ${i + 1}`}
              style={{ padding: 0, border: "1px solid var(--border)", lineHeight: 0 }}
            >
              <img
                src={url}
                alt={`фотография ${i + 1}`}
                style={{ display: "block", maxHeight: "10rem" }}
              />
            </button>
            {isStaff ? (
              <button
                type="button"
                onClick={() => void remove(i)}
                aria-label={`убрать фотографию ${i + 1}`}
                title="убрать фотографию (доступно модераторке)"
                style={{ position: "absolute", top: 0, right: 0 }}
              >
                ×
              </button>
            ) : null}
          </span>
        ))}
      </p>
      {error ? <p style={{ color: "var(--error)" }}>{error}</p> : null}
      <small style={{ color: "var(--muted)" }}>
        {isStaff ? "вы можете убрать фотографию крестиком" : null}
      </small>

      {lightbox ? (
        <div
          role="dialog"
          aria-label="фотография"
          onClick={() => setLightbox(null)}
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.8)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 1000,
            cursor: "pointer",
          }}
        >
          <img src={lightbox} alt="фотография" style={{ maxHeight: "90vh", maxWidth: "90vw" }} />
        </div>
      ) : null}
    </section>
  );
}
