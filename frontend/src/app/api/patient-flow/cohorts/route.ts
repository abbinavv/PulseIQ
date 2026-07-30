import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function GET(request: NextRequest) {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;

  if (!accessToken) {
    return NextResponse.json({ detail: "Not authenticated" }, { status: 401 });
  }

  const backendResponse = await fetch(
    `${API_BASE_URL}/api/v1/patient-flow/cohorts?${request.nextUrl.searchParams.toString()}`,
    { headers: { Authorization: `Bearer ${accessToken}` } },
  );

  const body = await backendResponse.json();
  return NextResponse.json(body, { status: backendResponse.status });
}
