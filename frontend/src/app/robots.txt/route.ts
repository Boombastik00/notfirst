// /robots.txt — обычный маршрут вместо metadata-хелпера:
// нужен yandex-специфичный clean-param которого нет в типах next
const site = process.env.NEXT_PUBLIC_SITE_URL ?? "https://notfirst.ru";

export const dynamic = "force-static";

export function GET() {
  const lines = [
    "User-agent: *",
    "Allow: /",
    "Disallow: /home",
    "Disallow: /onboarding",
    "Disallow: /profile",
    "Disallow: /favorites",
    "Disallow: /notifications",
    "Disallow: /subscriptions",
    "Disallow: /write",
    "Disallow: /moderation",
    "Disallow: /editing",
    "Disallow: /api/",
    "Disallow: /admin/",
    "Disallow: /u/search",
    "",
    "User-agent: Yandex",
    "Allow: /",
    "Disallow: /home",
    "Disallow: /onboarding",
    "Disallow: /profile",
    "Disallow: /favorites",
    "Disallow: /notifications",
    "Disallow: /subscriptions",
    "Disallow: /write",
    "Disallow: /moderation",
    "Disallow: /editing",
    "Disallow: /api/",
    "Disallow: /admin/",
    "Disallow: /u/search",
    "Clean-param: q&country&profession&field&obstacle&theme&story_type&sort&page&show&limit&community_only",
    `Host: ${site.replace(/^https?:\/\//, "")}`,
    "",
    `Sitemap: ${site}/sitemap.xml`,
    "",
  ];
  return new Response(lines.join("\n"), {
    headers: { "content-type": "text/plain; charset=utf-8" },
  });
}
