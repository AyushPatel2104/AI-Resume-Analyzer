"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";

import {
  resolveDashboardGatePhase,
  shouldRenderDashboardChildren,
} from "@/components/auth/dashboard-session-gate.logic";
import { SessionVerificationScreen } from "@/components/auth/SessionVerificationScreen";
import { bootstrapClientSession } from "@/services/api";
import { isLoginRedirectCommitted, redirectToLogin } from "@/services/session-recovery";

type Props = {
  children: ReactNode;
};

/**
 * Cookie-backed session check in the browser (API HttpOnly cookie is not visible to Next.js edge/SSR).
 */
export function DashboardSessionGate({ children }: Props) {
  const pathname = usePathname();
  const [ready, setReady] = useState(false);
  const [redirecting, setRedirecting] = useState(false);
  const bootstrapGeneration = useRef(0);

  useEffect(() => {
    let cancelled = false;
    const generation = ++bootstrapGeneration.current;

    void bootstrapClientSession().then((ok) => {
      if (cancelled || generation !== bootstrapGeneration.current) return;
      if (!ok) {
        setReady(false);
        setRedirecting(true);
        if (!isLoginRedirectCommitted()) {
          redirectToLogin(pathname);
        }
        return;
      }
      setRedirecting(false);
      setReady(true);
    });

    return () => {
      cancelled = true;
    };
  }, [pathname]);

  const phase = resolveDashboardGatePhase(ready, redirecting);

  if (shouldRenderDashboardChildren(phase)) {
    return <>{children}</>;
  }

  return <SessionVerificationScreen redirecting={redirecting} />;
}