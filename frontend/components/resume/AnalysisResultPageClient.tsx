"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { DashboardHeader, DashboardHeaderAction } from "@/components/dashboard/DashboardHeader";
import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { ResultsView } from "@/components/resume/ResultsView";
import { colors } from "@/constants/colors";
import { radius } from "@/constants/radius";
import { spacing } from "@/constants/spacing";
import { textStyles } from "@/constants/typography";
import { fetchAnalysisById } from "@/services/api";
import type { AnalysisDetail } from "@/types/api";

type Props = {
  id: string;
};

export function AnalysisResultPageClient({ id }: Props) {
  const [data, setData] = useState<AnalysisDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void fetchAnalysisById(id)
      .then((detail) => {
        if (!cancelled) setData(detail);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Unable to load analysis.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  return (
    <DashboardShell
      activePath={`/dashboard/results/${id}`}
      header={
        <DashboardHeader
          actions={
            <>
              <DashboardHeaderAction href="/dashboard/analyze" variant="secondary">
                New analysis
              </DashboardHeaderAction>
              <DashboardHeaderAction href="/dashboard" variant="primary">
                Overview
              </DashboardHeaderAction>
            </>
          }
          description="Explainable scoring, skill gaps, and recommendations for this resume–job pairing."
          eyebrow="Results"
          title={data ? `Match report · ${data.filename}` : "Match report"}
        />
      }
    >
      {error || !data ? (
        <div
          role="alert"
          style={{
            backgroundColor: colors.semantic.errorMuted,
            color: colors.semantic.error,
            borderRadius: radius.large,
            padding: spacing[5],
            fontSize: textStyles.bodySmall.fontSize,
          }}
        >
          {error ?? "Analysis not found."}{" "}
          <Link href="/dashboard/analyze" style={{ textDecoration: "underline" }}>
            Start a new analysis
          </Link>
        </div>
      ) : (
        <>
          <ResultsView data={data} />
          <p className="mt-6" style={{ fontSize: textStyles.bodySmall.fontSize }}>
            <Link href={`/dashboard/applications?job=${data.job_id}&resume=${data.resume_id}`}>
              Track this application in your pipeline
            </Link>
          </p>
        </>
      )}
    </DashboardShell>
  );
}