import type { ReactNode } from "react";

import { DashboardSessionGate } from "@/components/auth/DashboardSessionGate";
import { ToastProvider } from "@/components/common/ToastProvider";

type DashboardLayoutProps = {
  children: ReactNode;
};

/** Route shell for dashboard pages (client session gate). */
export default function DashboardLayout({ children }: DashboardLayoutProps) {
  return (
    <ToastProvider>
      <DashboardSessionGate>{children}</DashboardSessionGate>
    </ToastProvider>
  );
}