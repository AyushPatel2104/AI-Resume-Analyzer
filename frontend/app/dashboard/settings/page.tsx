import { ContentCard } from "@/components/dashboard/ContentCard";
import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { DashboardShell } from "@/components/dashboard/DashboardShell";
import { SettingsAccountClient } from "@/components/settings/SettingsAccountClient";

export default function SettingsPage() {
  return (
    <DashboardShell
      activePath="/dashboard/settings"
      header={
        <DashboardHeader
          description="Manage your profile, password, and account."
          eyebrow="Settings"
          title="Account"
        />
      }
    >
      <ContentCard description="Email cannot be changed in this release." title="Account management">
        <SettingsAccountClient />
      </ContentCard>
    </DashboardShell>
  );
}
