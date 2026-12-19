import { clerkMiddleware } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";

// /app is public: guests can use the full workspace. Clerk only adds optional account features,
// so nothing here redirects to sign-in. The backend enforces data access per request.
const hasClerkKeys = Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY && process.env.CLERK_SECRET_KEY);
const clerkHandler = hasClerkKeys ? clerkMiddleware() : null;

export default function middleware(req, event) {
  if (clerkHandler) return clerkHandler(req, event);
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)", "/(api|trpc)(.*)"],
};
