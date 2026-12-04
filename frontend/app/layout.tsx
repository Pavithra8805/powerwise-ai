import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PowerWise AI | Smarter home energy",
  description: "Turn household meter readings into clear energy insights, forecasts, and practical recommendations.",
  referrer: "no-referrer",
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
