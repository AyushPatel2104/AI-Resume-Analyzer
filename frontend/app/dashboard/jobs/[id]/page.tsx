import { JobDetailPageClient } from "@/components/jobs/JobDetailPageClient";

type PageProps = {
  params: Promise<{ id: string }>;
};

export default async function JobDetailPage({ params }: PageProps) {
  const { id } = await params;
  return <JobDetailPageClient id={id} />;
}