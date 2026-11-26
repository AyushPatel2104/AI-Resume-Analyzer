import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

/**
 * Dashboard auth is enforced in the browser via credentialed GET /auth/me (B2d).
 * The HttpOnly session cookie is set on the API origin and is not available here on the Next.js origin.
 */
export function middleware(request: NextRequest) {
  void request;
  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*"],
};