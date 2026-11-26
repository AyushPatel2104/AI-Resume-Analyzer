"use client";

import { Loader2 } from "lucide-react";

import { sessionSpinnerClassNames } from "@/components/auth/dashboard-session-gate.logic";

type SessionVerificationScreenProps = {
  redirecting?: boolean;
};

export function SessionVerificationScreen({ redirecting = false }: SessionVerificationScreenProps) {
  const heading = redirecting ? "Redirecting to sign in" : "Preparing your workspace";
  const message = redirecting
    ? "Your session ended. Taking you to the sign-in page…"
    : "Securely verifying your session…";

  return (
    <main
      aria-busy="true"
      className="flex min-h-screen flex-col items-center justify-center bg-background px-4 py-12"
      role="status"
    >
      <span className="sr-only">{message}</span>
      <div className="flex w-full max-w-md flex-col items-center gap-6 text-center">
        <div
          className="flex size-14 items-center justify-center rounded-2xl border border-border bg-card shadow-sm"
          aria-hidden
        >
          <Loader2 aria-hidden className={sessionSpinnerClassNames()} />
        </div>
        <div className="flex flex-col gap-2">
          <h1 className="text-xl font-semibold tracking-tight text-foreground">{heading}</h1>
          <p className="text-sm text-muted-foreground">{message}</p>
        </div>
        <p className="text-xs text-muted-foreground">AI Resume Analyzer</p>
      </div>
    </main>
  );
}