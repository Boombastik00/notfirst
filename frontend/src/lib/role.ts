import { cookies } from "next/headers";

// роль смотрящей для серверных обёрток приватных рабочих страниц:
// внутренние разделы не должны даже рендериться тем, кому туда нельзя
const backend = process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000";

export async function getViewerRole(): Promise<string | null> {
  const store = await cookies();
  const cookieHeader = store.toString();
  if (!cookieHeader.includes("nf_session")) return null;
  try {
    const resp = await fetch(`${backend}/api/v1/auth/me`, {
      headers: { cookie: cookieHeader },
      cache: "no-store",
    });
    if (!resp.ok) return null;
    return ((await resp.json()) as { role: string }).role;
  } catch {
    return null;
  }
}
