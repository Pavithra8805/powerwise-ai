import { EmailAction } from "@/components/email-action";

type PasswordResetPageProps = {
  searchParams: Promise<{ token?: string | string[] }>;
};

export default async function PasswordResetPage({
  searchParams,
}: PasswordResetPageProps) {
  const { token } = await searchParams;
  return (
    <EmailAction
      mode="reset"
      token={typeof token === "string" ? token : ""}
    />
  );
}
