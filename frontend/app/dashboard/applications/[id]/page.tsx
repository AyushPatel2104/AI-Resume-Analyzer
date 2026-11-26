import { ApplicationDetailPageClient } from "@/components/applications/ApplicationDetailPageClient";

type PageProps = {
  params: Promise<{ id: string }>;
};

export default async function ApplicationDetailPage({ params }: PageProps) {
  const { id } = await params;
  return <ApplicationDetailPageClient id={id} />;
}