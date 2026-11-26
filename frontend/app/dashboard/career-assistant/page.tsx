import { CareerAssistantClient } from "@/components/career/CareerAssistantClient";
import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { DashboardShell } from "@/components/dashboard/DashboardShell";

export default function CareerAssistantPage() {
  return (
    <DashboardShell
      activePath="/dashboard/career-assistant"
      header={
        <DashboardHeader
          description="Structured, rule-based coaching from your stored resume and job data — not open-ended LLM chat."
          eyebrow="Assistant"
          title="Career Assistant"
        />
      }
    >
      <CareerAssistantClient />
    </DashboardShell>
  );
}