import Link from "next/link";
import { cookies } from "next/headers";

import SiteHeader from "@/components/SiteHeader";
import { getViewer } from "@/lib/viewer";

const backend = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";

export const dynamic = "force-dynamic";

interface SubscribedAuthor {
  id: string;
  display_name: string;
  avatar_url: string | null;
}

interface SubscriptionStoryItem {
  slug: string;
  title: string;
  woman_name: string;
  short_description: string;
  is_anonymous: boolean;
  country: string | null;
  profession: string | null;
  published_at: string;
}

export default async function SubscriptionsPage() {
  const viewer = await getViewer();
  const cookieHeader = (await cookies()).toString();

  if (!viewer.isAuthed) {
    return (
      <>
        <SiteHeader />
        <main>
          <h1>подписки</h1>
          <p>
            <Link href="/login">войдите</Link>, чтобы читать новое от авторок, на которых вы
            подписаны
          </p>
        </main>
      </>
    );
  }

  const [authorsResp, feedResp] = await Promise.all([
    fetch(`${backend}/api/v1/subscriptions`, {
      headers: { cookie: cookieHeader },
      cache: "no-store",
    }),
    fetch(`${backend}/api/v1/subscriptions/feed`, {
      headers: { cookie: cookieHeader },
      cache: "no-store",
    }),
  ]);
  const authorsData = authorsResp.ok ? await authorsResp.json() : null;
  const authors: SubscribedAuthor[] = authorsData?.items ?? [];
  const feed = feedResp.ok ? ((await feedResp.json()) as SubscriptionStoryItem[]) : [];

  return (
    <>
      <SiteHeader />
      <main>
        <h1>подписки</h1>

        <section>
          <h2>авторки, на которых вы подписаны</h2>
          {authors.length === 0 ? (
            <p>пока никого — откройте профиль авторки и нажмите «подписаться»</p>
          ) : (
            <ul>
              {authors.map((a) => (
                <li key={a.id}>
                  <Link href={`/u/${a.id}`}>{a.display_name}</Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h2>новое от подписок</h2>
          {feed.length === 0 ? (
            <p>новых историй пока нет</p>
          ) : (
            feed.map((s) => (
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
            ))
          )}
        </section>
      </main>
    </>
  );
}
