"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApplicationDetailClient } from "@/components/applications/ApplicationDetailClient";
import { DashboardHeader, DashboardHeaderAction } from "@/components/dashboard/DashboardHeader";
import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { colors } from "@/constants/colors";
import { textStyles } from "@/constants/typography";
import { fetchApplicationById } from "@/services/api";
import type { ApplicationDetail } from "@/types/api";

type Props = {
  id: string;
};

export function ApplicationDetailPageClient({ id }: Props) {
  const [app, setApp] = useState<ApplicationDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void fetchApplicationById(id)
      .then((detail) => {
        if (!cancelled) setApp(detail);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Application not found.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  return (
    <DashboardShell
      activePath="/dashboard/applications"
      header={
        <DashboardHeader
          actions={
            <DashboardHeaderAction href="/dashboard/applications" variant="secondary">
              Back to pipeline
            </DashboardHeaderAction>
          }
          description={app ? `${app.job.company_name ?? ""} · ${app.status}` : undefined}
          eyebrow="Application"
          title={app?.job.title ?? "Application"}
        />
      }
    >
      {error || !app ? (
        <p style={{ color: colors.semantic.error, fontSize: textStyles.bodySmall.fontSize }}>
          {error ?? "Not found."}{" "}
          <Link href="/dashboard/applications">Return to applications</Link>
        </p>
      ) : (
        <ApplicationDetailClient initial={app} />
      )}
    </DashboardShell>
  );
}