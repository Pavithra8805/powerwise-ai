import { EmailAction } from "@/components/email-action";

type VerificationPageProps = {
  searchParams: Promise<{ token?: string | string[] }>;
};

export default async function VerificationPage({
  searchParams,
}: VerificationPageProps) {
  const { token } = await searchParams;
  return (
    <EmailAction
      mode="verify"
      token={typeof token === "string" ? token : ""}
    />
  );
}
