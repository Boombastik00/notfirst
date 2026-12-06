import Link from "next/link";

import WriteChoice from "@/components/WriteChoice";
import WriteForm from "@/components/WriteForm";
import { getViewerRole } from "@/lib/role";

// писательницы сразу видят форму, остальные — выбор:
// предложить историю или героиню
const AUTHOR_ROLES = new Set(["admin", "editor"]);

export const dynamic = "force-dynamic";

export default async function WritePage() {
  const role = await getViewerRole();
  if (!role) {
    return (
      <main>
        <h1>истории</h1>
        <p>этот раздел доступен после входа</p>
        <p>
          <Link href="/login">войти</Link>
        </p>
      </main>
    );
  }
  if (!AUTHOR_ROLES.has(role)) {
    return <WriteChoice />;
  }
  return <WriteForm />;
}
