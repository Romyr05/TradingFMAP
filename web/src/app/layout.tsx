import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Trading",
  description: "Trading app",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
