import { ContentCard } from "@/components/dashboard/ContentCard";
import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { ResumeLibraryClient } from "@/components/resume/ResumeLibraryClient";

export default function ResumesPage() {
  return (
    <DashboardShell
      activePath="/dashboard/resumes"
      header={
        <DashboardHeader
          description="Upload once, reuse your structured profile for every job analysis."
          eyebrow="Resumes"
          title="Resume library"
        />
      }
    >
      <ContentCard description="PDF and DOCX up to 5 MB. Parsed fields come from your document only." title="Your resumes">
        <ResumeLibraryClient initialResumes={[]} />
      </ContentCard>
    </DashboardShell>
  );
}