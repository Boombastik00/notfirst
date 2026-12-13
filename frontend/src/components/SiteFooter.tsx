import Link from "next/link";

const LINKS = [
  { href: "/legal/terms", label: "пользовательское соглашение" },
  { href: "/legal/privacy", label: "обработка данных" },
  { href: "/legal/community-rules", label: "правила сообщества" },
  { href: "/legal/recommendations", label: "рекомендательные технологии" },
  { href: "/legal/cookies", label: "cookies" },
  { href: "/legal/content-license", label: "лицензия на истории" },
  { href: "/legal/moderation", label: "модерация" },
  { href: "/legal/data-deletion", label: "удаление данных" },
];

export default function SiteFooter() {
  return (
    <footer>
      {/* уведомление о рекомендательных технологиях обязано быть видимым (149-фз) */}
      <p>
        <Link href="/legal/recommendations">на информационном ресурсе применяются рекомендательные технологии</Link>
      </p>

      {/* простыня ссылок пряталась в раскрывающийся список: не перегружает страницу */}
      <nav aria-label="документы">
        <details>
          <summary>документы</summary>
          <ul
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: "0.25rem 0.75rem",
              listStyle: "none",
              padding: 0,
            }}
          >
            {LINKS.map((link) => (
              <li key={link.href}>
                <Link href={link.href}>{link.label}</Link>
              </li>
            ))}
          </ul>
        </details>
      </nav>

      <p>
        <Link href="/legal/contacts">контакты</Link> · 18+ · «не первая», открытый волонтёрский проект
      </p>
    </footer>
  );
}
