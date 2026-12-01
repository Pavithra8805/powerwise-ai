import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PowerWise AI | Energy overview",
  description: "Understand household electricity use with clear, data-driven insights.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
