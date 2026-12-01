import { cookies } from "next/headers";

// общая серверная проверка «кто сейчас смотрит» для страниц каталога и историй
const backend = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";

export interface Viewer {
  isAuthed: boolean;
  favoriteSlugs: Set<string>;
  // для кнопки «спасибо»: что уже поблагодарено
  thankedSlugs: Set<string>;
  // для страницы истории: свои комментарии и права на удаление
  userId: string | null;
  role: string | null;
}

export async function getViewer(): Promise<Viewer> {
  const store = await cookies();
  const cookieHeader = store.toString();
  if (!cookieHeader.includes("nf_session")) {
    return {
      isAuthed: false,
      favoriteSlugs: new Set(),
      thankedSlugs: new Set(),
      userId: null,
      role: null,
    };
  }

  try {
    const [meResp, favResp, thanksResp] = await Promise.all([
      fetch(`${backend}/api/v1/auth/me`, {
        headers: { cookie: cookieHeader },
        cache: "no-store",
      }),
      fetch(`${backend}/api/v1/favorites`, {
        headers: { cookie: cookieHeader },
        cache: "no-store",
      }),
      fetch(`${backend}/api/v1/thanks`, {
        headers: { cookie: cookieHeader },
        cache: "no-store",
      }),
    ]);
    if (!meResp.ok) {
      return {
        isAuthed: false,
        favoriteSlugs: new Set(),
        thankedSlugs: new Set(),
        userId: null,
        role: null,
      };
    }
    const me = (await meResp.json()) as { id: string; role: string };
    const slugs = favResp.ok
      ? (((await favResp.json()).items as { slug: string }[]).map((i) => i.slug))
      : [];
    // какие истории поблагодарила сама — для начального состояния кнопки
    const thanked = thanksResp.ok ? ((await thanksResp.json()) as string[]) : [];
    return {
      isAuthed: true,
      favoriteSlugs: new Set(slugs),
      thankedSlugs: new Set(thanked),
      userId: me.id,
      role: me.role,
    };
  } catch {
    return {
      isAuthed: false,
      favoriteSlugs: new Set(),
      thankedSlugs: new Set(),
      userId: null,
      role: null,
    };
  }
}
