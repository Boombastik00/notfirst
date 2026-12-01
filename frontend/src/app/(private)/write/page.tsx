import Link from "next/link";

import WriteForm from "@/components/WriteForm";
import { getViewerRole } from "@/lib/role";

// официальные истории пишут авторки и создательница: форма не рендерится
// остальным даже если они дошли до адреса руками
const AUTHOR_ROLES = new Set(["admin", "editor"]);

export const dynamic = "force-dynamic";

export default async function WritePage() {
  const role = await getViewerRole();
  if (!role || !AUTHOR_ROLES.has(role)) {
    return (
      <main>
        <h1>официальная история</h1>
        <p>написание официальных историй доступно авторкам проекта</p>
        <p>
          свою историю сообщества можно отправить с главной страницы — она тоже
          попадёт в каталог после модерации
        </p>
        <p>
          <Link href="/">← на главную</Link>
        </p>
      </main>
    );
  }
  return <WriteForm />;
}
