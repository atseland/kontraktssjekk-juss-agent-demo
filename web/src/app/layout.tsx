import type { Metadata } from "next";
import { Literata, Schibsted_Grotesk } from "next/font/google";
import { Leverandorer } from "./leverandorer";
import "./globals.css";

const grotesk = Schibsted_Grotesk({ subsets: ["latin"], variable: "--font-grotesk" });
const literata = Literata({ subsets: ["latin"], variable: "--font-literata", style: ["normal", "italic"] });

export const metadata: Metadata = {
  title: "Kontraktssjekk",
  description: "Gjennomgang av kontrakter om oppføring av bolig, med kildekontrollerte lovsitater.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="nb" className={`${grotesk.variable} ${literata.variable}`}>
      <body>
        <Leverandorer>{children}</Leverandorer>
      </body>
    </html>
  );
}
