import { ContentCard } from "@/components/dashboard/ContentCard";
import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { JobLibraryClient } from "@/components/jobs/JobLibraryClient";

export default function JobsPage() {
  return (
    <DashboardShell
      activePath="/dashboard/jobs"
      header={
        <DashboardHeader
          description="Save jobs from a public URL or manual entry, then reuse them for analyses."
          eyebrow="Jobs"
          title="Job library"
        />
      }
    >
      <ContentCard description="URL import only supports publicly accessible pages." title="My jobs">
        <JobLibraryClient initialJobs={[]} />
      </ContentCard>
    </DashboardShell>
  );
}