import type { ReactNode } from "react";

// кружок аватарки: одинаковый во всех местах
// размер: маленький (уведомления) · средний (комментарии) · большой (профиль)
const SIZES = {
  small: { size: "1.4rem", fontSize: "0.7rem" },
  medium: { size: "2.2rem", fontSize: "0.9rem" },
  large: { size: "5rem", fontSize: "1.6rem" },
} as const;

export default function Avatar({
  url,
  name,
  size = "medium",
}: {
  url: string | null;
  name: string;
  size?: keyof typeof SIZES;
}) {
  const { size: px, fontSize } = SIZES[size];
  const letter = (name || "п").trim().charAt(0).toLowerCase();

  if (url) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={url}
        alt=""
        width={px}
        height={px}
        style={{
          width: px,
          height: px,
          borderRadius: "50%",
          objectFit: "cover",
          flexShrink: 0,
          display: "inline-block",
          verticalAlign: "middle",
        }}
      />
    );
  }
  return (
    <span
      aria-hidden
      style={{
        width: px,
        height: px,
        borderRadius: "50%",
        background: "var(--panel-accent)",
        color: "var(--muted)",
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        fontSize,
        flexShrink: 0,
        verticalAlign: "middle",
      }}
    >
      {letter}
    </span>
  );
}

export function AvatarRow({
  url,
  name,
  children,
  size,
}: {
  url: string | null;
  name: string;
  children: ReactNode;
  size?: keyof typeof SIZES;
}) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
      <Avatar url={url} name={name} size={size} />
      {children}
    </span>
  );
}
