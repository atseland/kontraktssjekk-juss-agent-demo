import { Arbeidsflate } from "@/komponenter/Arbeidsflate";

export default async function Side({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Arbeidsflate id={id} />;
}
