"use client";

import { AnimatePresence, motion } from "motion/react";
import { useEffect } from "react";
import type { Funn, Kontrakt } from "@/lib/api";
import type { Fase } from "@/lib/juss";
import { Funndetalj } from "./Funndetalj";
import { Funnliste } from "./Funnliste";

type Props = {
  kjoringId: string;
  fase: Fase;
  funn: Funn[];
  rekkefolge: Funn[];
  kontrakt: Kontrakt | null;
  valgt: Funn | null;
  onVelg: (f: Funn | null) => void;
  laster: boolean;
};

export function Funnpanel({ kjoringId, fase, funn, rekkefolge, kontrakt, valgt, onVelg, laster }: Props) {
  const indeks = valgt ? rekkefolge.findIndex((f) => f.id === valgt.id) : -1;

  // Tastatur: j/k eller piltaster blar, Esc går tilbake til listen.
  useEffect(() => {
    function tast(e: KeyboardEvent) {
      const mal = e.target as HTMLElement;
      if (mal.closest("input, textarea, [contenteditable]") || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "Escape" && valgt) onVelg(null);
      if (!rekkefolge.length) return;
      if (e.key === "j" || e.key === "ArrowDown") {
        e.preventDefault();
        onVelg(rekkefolge[Math.min(rekkefolge.length - 1, indeks + 1)]);
      }
      if (e.key === "k" || e.key === "ArrowUp") {
        e.preventDefault();
        onVelg(rekkefolge[Math.max(0, indeks - 1)]);
      }
    }
    window.addEventListener("keydown", tast);
    return () => window.removeEventListener("keydown", tast);
  }, [indeks, onVelg, rekkefolge, valgt]);

  return (
    <aside
      aria-label="Funn"
      className="relative flex min-h-0 flex-col overflow-hidden border-l border-linje bg-papir"
    >
      <AnimatePresence mode="popLayout" initial={false}>
        {valgt ? (
          <motion.div
            key="detalj"
            className="flex min-h-0 flex-1 flex-col"
            initial={{ x: 32, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 32, opacity: 0 }}
            transition={{ duration: 0.22, ease: [0.2, 0.7, 0.2, 1] }}
          >
            <Funndetalj
              kjoringId={kjoringId}
              funn={valgt}
              alle={funn}
              rekkefolge={rekkefolge}
              indeks={indeks}
              kontrakt={kontrakt}
              laast={fase === "ferdig" || fase === "feilet"}
              onVelg={onVelg}
            />
          </motion.div>
        ) : (
          <motion.div
            key="liste"
            className="flex min-h-0 flex-1 flex-col"
            initial={{ x: -32, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: -32, opacity: 0 }}
            transition={{ duration: 0.22, ease: [0.2, 0.7, 0.2, 1] }}
          >
            <Funnliste fase={fase} funn={funn} onVelg={onVelg} laster={laster} />
          </motion.div>
        )}
      </AnimatePresence>
    </aside>
  );
}
