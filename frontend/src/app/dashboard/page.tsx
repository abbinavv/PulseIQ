import { redirect } from "next/navigation";

import { LogoutButton } from "@/components/logout-button";

interface CurrentUser {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  department_id: string | null;
}

async function getCurrentUser(): Promise<CurrentUser | null> {
  const { cookies } = await import("next/headers");
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;
  if (!accessToken) return null;

  const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });

  if (!response.ok) return null;
  return response.json();
}

export default async function DashboardPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login");
  }

  return (
    <div className="p-8">
      <div className="flex items-start justify-between">
        <h1 className="text-2xl font-bold">Hospital Operations Dashboard</h1>
        <LogoutButton />
      </div>
      <p className="mt-4 text-muted-foreground">
        Signed in as <strong>{user.full_name}</strong> ({user.email}) — role:{" "}
        <code>{user.role}</code>
      </p>
      <p className="mt-2 text-sm text-muted-foreground">
        This is the Phase 1 placeholder. Module 1&apos;s real KPI dashboard arrives in Phase 2.
      </p>
    </div>
  );
}
