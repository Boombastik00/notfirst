import type { Metadata } from "next";
import type { ReactNode } from "react";

// экраны входа и регистрации не несут поисковой ценности
export const metadata: Metadata = {
  title: "регистрация — не первая",
  robots: { index: false, follow: true },
};

export default function RegisterLayout({ children }: { children: ReactNode }) {
  return children;
}
