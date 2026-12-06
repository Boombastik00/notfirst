import type { Metadata } from "next";
import type { ReactNode } from "react";

// экраны входа и регистрации не несут поисковой ценности
export const metadata: Metadata = {
  title: "вход — не первая",
  robots: { index: false, follow: true },
};

export default function LoginLayout({ children }: { children: ReactNode }) {
  return children;
}
