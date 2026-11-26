"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { DashboardHeader, DashboardHeaderAction } from "@/components/dashboard/DashboardHeader";
import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { ResumeDetailActions } from "@/components/resume/ResumeDetailActions";
import { ResumeIntelligencePanel } from "@/components/resume/ResumeIntelligencePanel";
import { ResumeProfileSections } from "@/components/resume/ResumeProfileSections";
import { colors } from "@/constants/colors";
import { textStyles } from "@/constants/typography";
import { fetchResumeById } from "@/services/api";
import type { ResumeDetail } from "@/types/api";

type Props = {
  id: string;
};

export function ResumeDetailPageClient({ id }: Props) {
  const [resume, setResume] = useState<ResumeDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void fetchResumeById(id)
      .then((detail) => {
        if (!cancelled) setResume(detail);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Resume not found.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  return (
    <DashboardShell
      activePath={`/dashboard/resumes/${id}`}
      header={
        <DashboardHeader
          actions={
            <DashboardHeaderAction href="/dashboard/resumes" variant="secondary">
              Back to library
            </DashboardHeaderAction>
          }
          description={
            resume ? `${resume.original_filename} · uploaded ${new Date(resume.created_at).toLocaleString()}` : ""
          }
          eyebrow="Resume"
          title={resume?.name ?? "Resume"}
        />
      }
    >
      {error || !resume ? (
        <p style={{ color: colors.semantic.error, fontSize: textStyles.bodySmall.fontSize }}>
          {error ?? "Resume not found."}{" "}
          <Link href="/dashboard/resumes">Return to library</Link>
        </p>
      ) : (
        <div className="flex flex-col gap-8">
          <ResumeIntelligencePanel key={resume.id} resumeId={resume.id} />
          <div className="grid gap-6 lg:grid-cols-[1fr_18rem]">
            <ResumeProfileSections profile={resume.profile} />
            <ResumeDetailActions
              fileType={resume.file_type}
              initialName={resume.name}
              originalFilename={resume.original_filename}
              resumeId={resume.id}
            />
          </div>
        </div>
      )}
    </DashboardShell>
  );
}