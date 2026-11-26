"use client";

import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";

import { Sidebar } from "@/components/dashboard/Sidebar";
import { colors } from "@/constants/colors";
import { radius } from "@/constants/radius";
import { spacing } from "@/constants/spacing";
import { textStyles } from "@/constants/typography";
import { zIndex } from "@/constants/zIndex";

export type DashboardShellProps = {
  activePath: string;
  header: ReactNode;
  children: ReactNode;
};

/**
 * Dashboard layout with desktop sidebar and mobile slide-in navigation.
 */
export function DashboardShell({ activePath, header, children }: DashboardShellProps) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const mobileNavId = useId();
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);

  const closeMobileNav = useCallback(() => setMobileNavOpen(false), []);

  useEffect(() => {
    if (!mobileNavOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") closeMobileNav();
    };
    document.addEventListener("keydown", onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeButtonRef.current?.focus();
    const menuButton = menuButtonRef.current;
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
      menuButton?.focus();
    };
  }, [closeMobileNav, mobileNavOpen]);

  return (
    <div
      className="min-h-screen lg:grid lg:grid-cols-[17rem_1fr]"
      style={{ backgroundColor: colors.surface.backgroundSubtle }}
    >
      <aside className="hidden lg:block lg:sticky lg:top-0 lg:h-screen">
        <Sidebar activePath={activePath} onNavigate={closeMobileNav} variant="desktop" />
      </aside>

      {mobileNavOpen ? (
        <>
          <div
            aria-hidden="true"
            className="fixed inset-0 lg:hidden"
            onClick={closeMobileNav}
            style={{ backgroundColor: "rgba(9, 9, 11, 0.45)", zIndex: zIndex.overlay }}
          />
          <aside
            aria-label="Menu"
            aria-modal="true"
            className="fixed inset-y-0 left-0 w-[min(100%,17rem)] transform shadow-xl transition-transform duration-200 translate-x-0 lg:hidden"
            id={mobileNavId}
            role="dialog"
            style={{ backgroundColor: colors.surface.background, zIndex: zIndex.modal }}
          >
            <div
              className="flex items-center justify-between"
              style={{
                borderBottom: `1px solid ${colors.surface.border}`,
                padding: spacing[4],
              }}
            >
              <span style={{ fontSize: textStyles.body.fontSize, fontWeight: 600 }}>Menu</span>
              <button
                ref={closeButtonRef}
                aria-label="Close navigation menu"
                className="rounded-md border px-3 py-1"
                onClick={closeMobileNav}
                style={{ borderColor: colors.surface.border, fontSize: textStyles.bodySmall.fontSize }}
                type="button"
              >
                Close
              </button>
            </div>
            <Sidebar activePath={activePath} onNavigate={closeMobileNav} variant="mobile" />
          </aside>
        </>
      ) : null}

      <div className="flex min-w-0 flex-col">
        <div
          style={{
            backgroundColor: colors.surface.background,
            borderBottom: `1px solid ${colors.surface.border}`,
            paddingBlock: spacing[5],
            paddingInline: spacing[6],
          }}
        >
          <div className="mb-4 flex items-center gap-3 lg:hidden">
            <button
              ref={menuButtonRef}
              aria-controls={mobileNavId}
              aria-expanded={mobileNavOpen}
              aria-haspopup="dialog"
              aria-label="Open navigation menu"
              className="inline-flex items-center justify-center rounded-md border px-3 py-2"
              onClick={() => setMobileNavOpen(true)}
              style={{
                borderColor: colors.surface.border,
                borderRadius: radius.medium,
                color: colors.surface.foreground,
                fontSize: textStyles.bodySmall.fontSize,
                fontWeight: 600,
              }}
              type="button"
            >
              ☰ Menu
            </button>
          </div>
          {header}
        </div>
        <main
          className="flex-1"
          style={{
            paddingBlock: spacing[6],
            paddingInline: spacing[6],
          }}
        >
          <div className="mx-auto flex w-full max-w-7xl flex-col" style={{ gap: spacing[6] }}>
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}