import { ApplicationsBoard } from "@/components/applications/ApplicationsBoard";
import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { DashboardShell } from "@/components/dashboard/DashboardShell";

type PageProps = {
  searchParams: Promise<{ job?: string; resume?: string }>;
};

export default async function ApplicationsPage({ searchParams }: PageProps) {
  const params = await searchParams;

  return (
    <DashboardShell
      activePath="/dashboard/applications"
      header={
        <DashboardHeader
          description="Track saved jobs, applications, interviews, and outcomes — factual counts only."
          eyebrow="Tracker"
          title="Applications"
        />
      }
    >
      <ApplicationsBoard initialJobId={params.job} initialResumeId={params.resume} />
    </DashboardShell>
  );
}