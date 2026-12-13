import { cookies } from "next/headers";
import Link from "next/link";

import HeaderNavLink from "./HeaderNavLink";
import LogoutButton from "./LogoutButton";
import ThemeToggle from "./ThemeToggle";
import type { MeInfo } from "@/lib/api";

const MODERATION_ROLES = new Set(["admin", "moderator"]);
// редактура текста историй — редакторкам и создательнице
const EDITOR_ROLES = new Set(["admin", "editor"]);

// ссылка на sqladmin видна всему стаффу, вход туда всё равно ограничен ролями
const STAFF_ROLES = new Set(["admin", "editor", "moderator"]);

// админка живёт за тем же доменом: /admin проксируется на api и в деве и в проду,
// абсолютные адреса портов ломались на проде (localhost:8000 там не существует)
const ADMIN_URL = "/admin/";

async function fetchMe(): Promise<MeInfo | null> {
  const backend = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";
  try {
    const store = await cookies();
    const resp = await fetch(`${backend}/api/v1/auth/me`, {
      headers: { cookie: store.toString() },
      cache: "no-store",
    });
    if (!resp.ok) return null;
    return (await resp.json()) as MeInfo;
  } catch {
    return null;
  }
}

export default async function SiteHeader() {
  const me = await fetchMe();

  return (
    <header>
      <nav>
        <ul>
          <li>
            <Link href="/">не первая</Link>
          </li>
          <li>
            <HeaderNavLink href="/" exact>
              главная
            </HeaderNavLink>
          </li>
          <li>
            <HeaderNavLink href="/catalog">каталог</HeaderNavLink>
          </li>
          <li>
            <ThemeToggle />
          </li>
          {me ? (
            <>
              <li>
                <Link href="/profile">
                  профиль
                  {me.display_name ? `: ${me.display_name}` : ""}
                  {me.has_rejection_notice ? "!" : ""}
                </Link>
              </li>
              <li>
                <Link href="/notifications">
                  уведомления{me.unread_count > 0 ? `: ${me.unread_count}!` : ""}
                </Link>
              </li>
              <li>
                <Link href="/favorites">сохранённое</Link>
              </li>
              {MODERATION_ROLES.has(me.role) ? (
                <li>
                  <Link href="/moderation">модерация</Link>
                </li>
              ) : null}
              {EDITOR_ROLES.has(me.role) ? (
                <li>
                  <Link href="/editing">редактура</Link>
                </li>
              ) : null}
              <li>
                <Link href="/write">истории</Link>
              </li>
              {STAFF_ROLES.has(me.role) ? (
                <li>
                  <a href={ADMIN_URL}>админка</a>
                </li>
              ) : null}
              <li>
                <LogoutButton />
              </li>
            </>
          ) : (
            <li>
              <Link href="/login">войти</Link>
            </li>
          )}
        </ul>
      </nav>
    </header>
  );
}
