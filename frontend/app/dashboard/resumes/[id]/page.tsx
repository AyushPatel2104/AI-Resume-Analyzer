import { ResumeDetailPageClient } from "@/components/resume/ResumeDetailPageClient";

type PageProps = {
  params: Promise<{ id: string }>;
};

export default async function ResumeDetailPage({ params }: PageProps) {
  const { id } = await params;
  return <ResumeDetailPageClient id={id} />;
}