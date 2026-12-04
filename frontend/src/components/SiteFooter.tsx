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
  { href: "/legal/contacts", label: "контакты" },
];

export default function SiteFooter() {
  return (
    <footer>
      <nav>
        <ul style={{ display: "flex", flexWrap: "wrap", gap: "0.25rem 0.75rem", listStyle: "none", padding: 0 }}>
          {LINKS.map((link) => (
            <li key={link.href}>
              <Link href={link.href}>{link.label}</Link>
            </li>
          ))}
        </ul>
      </nav>
      <p>
        <Link href="/legal/recommendations">на информационном ресурсе применяются рекомендательные технологии</Link>
      </p>
      <p>18+ · «не первая», открытый волонтёрский проект</p>
    </footer>
  );
}
