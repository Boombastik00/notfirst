import type { Metadata } from "next";
import type { ReactNode } from "react";

import SiteFooter from "@/components/SiteFooter";
import "./base.css";

export const metadata: Metadata = {
  title: "не первая",
  description: "истории женщин с которыми можно себя соотнести",
};

// тема применяется до первой отрисовки чтобы не было вспышки светлого
const THEME_BOOT = `(function(){try{var t=localStorage.getItem("nf-theme");if(t==="dark"||(!t&&window.matchMedia("(prefers-color-scheme: dark)").matches)){document.documentElement.classList.add("dark")}}catch(e){}})()`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ru" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_BOOT }} />
      </head>
      <body>
        {children}
        <SiteFooter />
      </body>
    </html>
  );
}
