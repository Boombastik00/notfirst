import Link from "next/link";

import ModerationPanel from "@/components/ModerationPanel";
import { getViewerRole } from "@/lib/role";

// роль проверяется на сервере до рендера: очередь модерации не показывается
// тем, кто дошёл сюда руками по адресу
const MODERATION_ROLES = new Set(["admin", "moderator"]);

export const dynamic = "force-dynamic";

export default async function ModerationPage() {
  const role = await getViewerRole();
  if (!role || !MODERATION_ROLES.has(role)) {
    return (
      <main>
        <h1>модерация историй</h1>
        <p>этот раздел — рабочее место модераторок</p>
        <p>
          <Link href="/">← на главную</Link>
        </p>
      </main>
    );
  }
  return <ModerationPanel />;
}
