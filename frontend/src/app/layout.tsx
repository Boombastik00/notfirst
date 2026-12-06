import type { Metadata } from "next";
import type { ReactNode } from "react";

import SiteFooter from "@/components/SiteFooter";
import "./base.css";

const site = process.env.NEXT_PUBLIC_SITE_URL ?? "https://notfirst.ru";

export const metadata: Metadata = {
  metadataBase: new URL(site),
  // подтверждение права собственности в google search console
  verification: {
    google: "kY_t3VbJWnXbO-CvXd2LUOqvPr-fzRsQjnn5Z9Y6Op8",
  },
  title: {
    default: "не первая — истории женщин",
    template: "%s",
  },
  description:
    "бесплатная платформа историй женщин: биографии и личные истории о преодолении, с которыми можно себя соотнести",
  alternates: { canonical: "/" },
  openGraph: {
    type: "website",
    siteName: "не первая",
    locale: "ru_RU",
  },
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
