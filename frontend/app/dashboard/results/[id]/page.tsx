import { AnalysisResultPageClient } from "@/components/resume/AnalysisResultPageClient";

type PageProps = {
  params: Promise<{ id: string }>;
};

export default async function ResultsPage({ params }: PageProps) {
  const { id } = await params;
  return <AnalysisResultPageClient id={id} />;
}