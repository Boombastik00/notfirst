import type { MetadataRoute } from "next";

import { LEGAL_DOCS } from "@/lib/legal-docs";

// sitemap.xml формируется next.js по этому маршруту: /sitemap.xml
// обновляется автоматически раз в час при первом обращении после ревалидации
const site = process.env.NEXT_PUBLIC_SITE_URL ?? "https://notfirst.ru";
const backend = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";

export const revalidate = 3600;

interface StoryCard {
  slug: string;
  published_at?: string;
}

async function publishedStories(): Promise<StoryCard[]> {
  try {
    const resp = await fetch(`${backend}/api/v1/stories?limit=50&sort=new`, {
      cache: "no-store",
    });
    if (!resp.ok) return [];
    const data = (await resp.json()) as { items: StoryCard[] };
    return data.items ?? [];
  } catch {
    return [];
  }
}

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const stories = await publishedStories();

  const storyEntries: MetadataRoute.Sitemap = stories.map((s) => ({
    url: `${site}/stories/${s.slug}`,
    lastModified: s.published_at ? new Date(s.published_at) : undefined,
    changeFrequency: "monthly",
    priority: 0.8,
  }));

  return [
    {
      url: site,
      changeFrequency: "daily",
      priority: 1,
    },
    {
      url: `${site}/catalog`,
      changeFrequency: "daily",
      priority: 0.9,
    },
    {
      url: `${site}/legal`,
      changeFrequency: "yearly",
      priority: 0.2,
    },
    ...LEGAL_DOCS.map((doc) => ({
      url: `${site}/legal/${doc.slug}`,
      changeFrequency: "yearly" as const,
      priority: 0.2,
    })),
    ...storyEntries,
  ];
}
