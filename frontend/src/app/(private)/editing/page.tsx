import Link from "next/link";

import EditingPanel from "@/components/EditingPanel";
import { getViewerRole } from "@/lib/role";

// редактура историй: текст правит редакторка, категории не трогает
const EDITOR_ROLES = new Set(["admin", "editor"]);

export const dynamic = "force-dynamic";

export default async function EditingPage() {
  const role = await getViewerRole();
  if (!role || !EDITOR_ROLES.has(role)) {
    return (
      <main>
        <h1>редактура</h1>
        <p>правка текстов историй — рабочее место редакторок</p>
        <p>
          <Link href="/">← на главную</Link>
        </p>
      </main>
    );
  }
  return <EditingPanel />;
}
