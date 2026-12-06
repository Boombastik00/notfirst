import { cookies } from "next/headers";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { Metadata } from "next";

import CommentsSection from "@/components/CommentsSection";
import StoryPhotos from "@/components/StoryPhotos";
import Avatar from "@/components/Avatar";
import FavoriteButton from "@/components/FavoriteButton";
import ThankButton from "@/components/ThankButton";
import SiteHeader from "@/components/SiteHeader";
import { getViewer } from "@/lib/viewer";

const backend = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";

export const dynamic = "force-dynamic";

const TYPE_LABELS: Record<string, string> = {
  verified_biography: "проверенная биография",
  community_story: "история сообщества",
};

const SOURCE_LABELS: Record<string, string> = {
  book: "книга",
  article: "статья",
  interview: "интервью",
  document: "документ",
  video: "видео",
  archive: "архив",
  other: "другое",
};

interface StoryDetail {
  slug: string;
  title: string;
  woman_name: string;
  short_description: string;
  full_text: string;
  story_type: string;
  is_anonymous: boolean;
  country: string | null;
  profession: string | null;
  age: string | null;
  tags: { name: string; group: string }[];
  sources: { title: string; url: string | null; source_type: string }[];
  photos: string[];
  id: string;
  author: { id: string; display_name: string; avatar_url: string | null } | null;
  idea_author: { id: string; display_name: string; avatar_url: string | null } | null;
  editor: { id: string; display_name: string; avatar_url: string | null } | null;
}

async function loadStory(slug: string): Promise<StoryDetail | null> {
  try {
    // cookie нужен чтобы авторка могла открыть свою неопубликованную историю
    const store = await cookies();
    const resp = await fetch(`${backend}/api/v1/stories/${slug}`, {
      headers: { cookie: store.toString() },
      cache: "no-store",
    });
    if (!resp.ok) return null;
    return (await resp.json()) as StoryDetail;
  } catch {
    return null;
  }
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const story = await loadStory(slug);
  return {
    title: story ? `${story.title} — не первая` : "история — не первая",
    description: story?.short_description,
    alternates: { canonical: `/stories/${slug}` },
    openGraph: story
      ? {
          type: "article",
          title: story.title,
          description: story.short_description,
        }
      : undefined,
  };
}

export default async function StoryPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const story = await loadStory(slug);
  if (!story) notFound();
  const viewer = await getViewer();

  const byGroup = (group: string) => story.tags.filter((t) => t.group === group);
  const groupTitle: Record<string, string> = {
    themes: "темы",
    obstacles: "сомнения, которые преодолела героиня",
    achievements: "достижения",
    fields: "сферы",
    life_circumstances: "жизненные обстоятельства",
  };

  return (
    <>
      <SiteHeader />
      <main>
        <article>
          <script
            type="application/ld+json"
            dangerouslySetInnerHTML={{
              __html: JSON.stringify({
                "@context": "https://schema.org",
                "@type": "Article",
                headline: story.title,
                description: story.short_description,
                inLanguage: "ru",
                articleSection: TYPE_LABELS[story.story_type] ?? story.story_type,
                author: {
                  "@type": "Person",
                  name: story.author ? story.author.display_name : "не первая",
                },
                ...(story.author
                  ? { url: `${process.env.NEXT_PUBLIC_SITE_URL ?? "https://notfirst.ru"}/u/${story.author.id}` }
                  : {}),
              }),
            }}
          />
          <h1>{story.title}</h1>
          <p>
            <FavoriteButton
              slug={story.slug}
              initial={viewer.favoriteSlugs.has(story.slug)}
              canToggle={viewer.isAuthed}
            />{" "}
            <ThankButton
              slug={story.slug}
              initial={viewer.thankedSlugs.has(story.slug)}
              canThank={viewer.isAuthed}
            />
          </p>
          <p>
            {story.is_anonymous ? "имя скрыто" : story.woman_name}
            {story.country ? ` · ${story.country}` : ""}
            {story.profession ? ` · ${story.profession}` : ""}
            {story.age ? ` · ${story.age}` : ""}
            {` · ${TYPE_LABELS[story.story_type] ?? story.story_type}`}
          </p>

          <p>{story.short_description}</p>

          {story.full_text.split(/\n{2,}/).map((paragraph, i) => (
            <p key={i}>{paragraph}</p>
          ))}

          {/* фотографии истории: сразу после текста, до комментариев */}
          <StoryPhotos
            slug={story.slug}
            storyId={story.id}
            photos={story.photos}
            isStaff={viewer.role !== null && ["admin", "moderator"].includes(viewer.role)}
          />

          {story.tags.length > 0 ? (
            <section>
              <h2>о героине</h2>
              {Object.entries(groupTitle).map(([group, title]) => {
                const names = byGroup(group).map((t) => t.name);
                return names.length > 0 ? (
                  <p key={group}>
                    <b>{title}:</b> {names.join(", ")}
                  </p>
                ) : null;
              })}
            </section>
          ) : null}

          {story.sources.length > 0 ? (
            <section>
              <h2>источники</h2>
              <ul>
                {story.sources.map((s, i) => (
                  <li key={i}>
                    {s.url ? (
                      <a href={s.url} rel="noopener noreferrer">
                        {s.title}
                      </a>
                    ) : (
                      s.title
                    )}{" "}
                    ({SOURCE_LABELS[s.source_type] ?? s.source_type})
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </article>

        <CommentsSection
          slug={story.slug}
          canComment={viewer.isAuthed}
          userId={viewer.userId}
          role={viewer.role}
        />

        {story.author ? (
          <p style={{ display: "flex", alignItems: "center", gap: "0.4rem", flexWrap: "wrap" }}>
            <span>авторка истории:</span>
            <Avatar url={story.author.avatar_url} name={story.author.display_name} size="medium" />
            <Link href={`/u/${story.author.id}`}>{story.author.display_name}</Link>
            {story.editor ? (
              <>
                <span>· под редакцией</span>
                <Avatar url={story.editor.avatar_url} name={story.editor.display_name} size="small" />
                <Link href={`/u/${story.editor.id}`}>{story.editor.display_name}</Link>
              </>
            ) : null}
          </p>
        ) : null}

        {story.idea_author ? (
          <p style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
            авторка идеи:{" "}
            <Avatar
              url={story.idea_author.avatar_url}
              name={story.idea_author.display_name}
              size="small"
            />
            <Link href={`/u/${story.idea_author.id}`}>{story.idea_author.display_name}</Link>
          </p>
        ) : null}

        <p>
          <Link href="/catalog">← в каталог</Link>
        </p>
      </main>
    </>
  );
}
