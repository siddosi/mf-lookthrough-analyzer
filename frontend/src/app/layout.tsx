import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LookThrough.AI — Mutual Fund Portfolio X-Ray & Quant Copilot",
  description:
    "AI-powered look-through analyzer for Indian mutual funds: combined stock exposure, sector & market-cap cuts, pairwise overlap, SIP XIRR vs benchmark, and grounded Gemini copilot.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full bg-slate-950 text-slate-100 font-sans selection:bg-emerald-500/30">
        {children}
      </body>
    </html>
  );
}
