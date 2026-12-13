"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

// ссылка шапки с активным состоянием: текущая страница подчёркнута,
// чтобы не догадываться где мы сейчас
export default function HeaderNavLink({
  href,
  children,
  exact = false,
}: {
  href: string;
  children: string;
  exact?: boolean;
}) {
  const pathname = usePathname();
  const active = exact
    ? pathname === href
    : pathname === href || pathname.startsWith(`${href}/`);
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      style={active ? { fontWeight: "bold" } : undefined}
    >
      {children}
    </Link>
  );
}
