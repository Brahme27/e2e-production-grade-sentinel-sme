import type { Metadata } from "next";
import { Nav } from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "Sentinel-SME: UK small-business insolvency early warning",
  description: "When, not just if: insolvency risk for UK companies from free Companies House and Gazette data.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full flex-col">
        <header className="bg-brand">
          <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-4 md:flex-row md:items-center md:justify-between">
            <div className="text-lg font-bold text-white">
              Sentinel-SME <span className="font-normal text-slate-300">· UK insolvency early warning</span>
            </div>
            <Nav />
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">{children}</main>
        <footer className="py-4 text-center text-xs text-slate-500">
          Portfolio project · built on free public data · supports, never replaces, a credit decision
        </footer>
      </body>
    </html>
  );
}
