import Link from "next/link";
import { cookies } from "next/headers";

import GlobalSearch from "@/components/GlobalSearch";
import HomeActions from "@/components/HomeActions";
import SiteHeader from "@/components/SiteHeader";
import { getViewer } from "@/lib/viewer";

const backend = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";

export const dynamic = "force-dynamic";

interface TagInfo {
  id: number;
  group_code: string;
  parent_id: number | null;
  name_ru: string;
}

interface DailyStory {
  story: {
    slug: string;
    title: string;
    woman_name: string;
    short_description: string;
    is_anonymous: boolean;
    country: string | null;
    profession: string | null;
  };
}

interface SubscriptionFeedItem {
  slug: string;
  title: string;
  woman_name: string;
  short_description: string;
  story_type: string;
  is_anonymous: boolean;
  country: string | null;
  profession: string | null;
}

export default async function HomePage() {
  const viewer = await getViewer();

  const [tagsResp, dailyResp, subsResp] = await Promise.all([
    fetch(`${backend}/api/v1/tags`, { cache: "no-store" }),
    fetch(`${backend}/api/v1/stories/daily`, { cache: "no-store" }),
    // лента подписок только вошедшим
    viewer.isAuthed
      ? fetch(`${backend}/api/v1/subscriptions/feed`, {
          headers: { cookie: (await cookies()).toString() },
          cache: "no-store",
        })
      : Promise.resolve(null),
  ]);
  const tags = tagsResp.ok ? ((await tagsResp.json()) as TagInfo[]) : [];
  const daily = dailyResp.ok ? ((await dailyResp.json()) as DailyStory) : null;
  const subsFeed =
    subsResp && subsResp.ok ? ((await subsResp.json()) as SubscriptionFeedItem[]) : [];

  const byGroup = (code: string) =>
    tags.filter((t) => t.group_code === code).map((t) => ({ id: t.id, name_ru: t.name_ru }));

  const obstacleCategories = tags
    .filter((t) => t.group_code === "obstacles" && t.parent_id === null)
    .map((cat) => ({
      id: cat.id,
      name_ru: cat.name_ru,
      children: tags
        .filter((t) => t.group_code === "obstacles" && t.parent_id === cat.id)
        .map((t) => ({ id: t.id, name_ru: t.name_ru })),
    }));

  return (
    <>
      <SiteHeader />
      <main>
        <h1>не первая</h1>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify({
              "@context": "https://schema.org",
              "@type": "WebSite",
              name: "не первая",
              description:
                "бесплатная платформа историй женщин: биографии и личные истории о преодолении",
              inLanguage: "ru",
              url: process.env.NEXT_PUBLIC_SITE_URL ?? "https://notfirst.ru",
            }),
          }}
        />
        <p>истории женщин, с которыми можно себя соотнести</p>

        <GlobalSearch />

        {/* живые темы: быстрый вход в каталог по тому что откликается */}
        <nav aria-label="быстрый поиск по темам">
          <p style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", margin: "0.25rem 0 0.75rem" }}>
            {byGroup("themes")
              .slice(0, 6)
              .map((t) => (
                <Link
                  key={t.id}
                  href={`/catalog?theme=${t.id}&show=1`}
                  style={{
                    border: "1px solid var(--border)",
                    borderRadius: "999px",
                    padding: "0.1rem 0.6rem",
                    display: "inline-block",
                  }}
                >
                  {t.name_ru}
                </Link>
              ))}
          </p>
        </nav>

        {/* короткий вход в каталог: не заставляем листать историю дня до кнопки */}
        <section style={{ borderTop: "1px solid var(--divider)", paddingTop: "0.75rem" }}>
          <h2>каталог историй</h2>
          <p style={{ color: "var(--muted)" }}>сортировка по темам, ситуациям и именам</p>
          <p>
            <Link href="/catalog">перейти в каталог</Link>
          </p>
        </section>

        {daily ? (
          <section>
            <h2>история дня</h2>
            <article>
              <h3>
                <Link href={`/stories/${daily.story.slug}`}>{daily.story.title}</Link>
              </h3>
              <p>
                {daily.story.is_anonymous ? "имя скрыто" : daily.story.woman_name}
                {daily.story.country ? ` · ${daily.story.country}` : ""}
                {daily.story.profession ? ` · ${daily.story.profession}` : ""}
              </p>
              <p>{daily.story.short_description}</p>
              <p>
                <Link href={`/stories/${daily.story.slug}`}>читать историю →</Link>
              </p>
            </article>
          </section>
        ) : null}

        {!viewer.isAuthed ? (
          <section style={{ borderTop: "1px solid var(--divider)", paddingTop: "0.75rem" }}>
            <h2>хотите получать истории под вашу ситуацию?</h2>
            <p style={{ color: "var(--muted)" }}>
              зарегистрируйтесь — персональные подборки и история дня, которая отзывается именно вам
            </p>
            <p>
              <Link href="/register">зарегистрироваться</Link>
            </p>
          </section>
        ) : null}

        {viewer.isAuthed && subsFeed.length > 0 ? (
          <>
            <hr />
            <section>
              <h2>новое от подписок</h2>
            {subsFeed.slice(0, 3).map((s) => (
              <article key={s.slug}>
                <h3>
                  <Link href={`/stories/${s.slug}`}>{s.title}</Link>
                </h3>
                <p>
                  {s.is_anonymous ? "имя скрыто" : s.woman_name}
                  {s.country ? ` · ${s.country}` : ""}
                  {s.profession ? ` · ${s.profession}` : ""}
                </p>
                <p>{s.short_description}</p>
              </article>
            ))}
            <p>
              <Link href="/subscriptions">все истории из подписок →</Link>
            </p>
            </section>
          </>
        ) : null}

        {viewer.isAuthed ? (
          <HomeActions
            options={{
              professions: byGroup("professions"),
              fields: byGroup("fields"),
              obstacleCategories,
            }}
            favoriteSlugs={[...viewer.favoriteSlugs]}
          />
        ) : null}
      </main>
    </>
  );
}
