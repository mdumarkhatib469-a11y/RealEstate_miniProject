"use client";

import { useState } from "react";
import { mediaUrl } from "@/lib/api";
import { demoImages, isDemoImage } from "@/lib/demo-images";
import type { PropertyType } from "@/lib/types";
import { cx } from "@/components/ui";

const TINT: Record<PropertyType, string> = {
  // One calm family of tints so a grid of cards reads as a set, with a hint of colour per type.
  residential_plot: "from-brand-100 via-brand-50 to-white text-brand-600",
  independent_house: "from-sky-100 via-sky-50 to-white text-sky-600",
  agricultural_land: "from-emerald-50 via-slate-50 to-white text-emerald-600",
  commercial_plot: "from-slate-100 via-slate-50 to-white text-slate-500",
  commercial_building: "from-indigo-50 via-slate-50 to-white text-indigo-500",
};

/** Line illustration for a property type; also used on the home page category tiles. */
export function CategoryIcon({ type, className = "h-14 w-14" }: { type: PropertyType; className?: string }) {
  const common = { fill: "none", stroke: "currentColor", strokeWidth: 1.5, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  switch (type) {
    case "agricultural_land":
      return <svg viewBox="0 0 48 48" className={className} {...common}><path d="M4 36h40M8 36c4-10 8-14 16-14s12 4 16 14M24 22V10M24 14c-3-3-6-3-8-2M24 12c3-3 6-3 8-2" /></svg>;
    case "independent_house":
      return <svg viewBox="0 0 48 48" className={className} {...common}><path d="M6 22 24 8l18 14M10 19v19h28V19M20 38V27h8v11" /></svg>;
    case "commercial_building":
      return <svg viewBox="0 0 48 48" className={className} {...common}><path d="M8 40V12h20v28M28 20h12v20M14 18h2M20 18h2M14 24h2M20 24h2M14 30h2M20 30h2M33 26h2M33 32h2M4 40h40" /></svg>;
    default:
      return <svg viewBox="0 0 48 48" className={className} {...common}><path d="M6 34 18 14l24 6-8 18z" strokeDasharray="3 3" /><path d="M18 14v-6M18 8l6 2-6 2" /></svg>;
  }
}

/** Bundled stock photos are always labelled: they do not depict the listed property. */
export function PropertyVisual({ type, image, propertyId, className }: { type: PropertyType; image?: string | null; propertyId?: string; className?: string }) {
  const src = mediaUrl(image ?? null);
  return <VisualImage key={`${type}:${src}:${propertyId}`} type={type} src={src} propertyId={propertyId} className={className} />;
}

function VisualImage({ type, src, propertyId, className }: { type: PropertyType; src: string | null; propertyId?: string; className?: string }) {
  const [failed, setFailed] = useState(false);
  const [demoFailed, setDemoFailed] = useState(false);
  const illustrative = !src || failed || isDemoImage(src);
  const chosen = src && !failed ? src : demoImages(type, propertyId)[0];
  if (!illustrative || !demoFailed) return (
    <div className={cx("relative h-full w-full", className)}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={chosen ?? ""} alt={illustrative ? `Illustrative ${type.replace(/_/g, " ")} stock photo; not this listing` : "Listing photo"}
        loading="lazy" decoding="async" className="h-full w-full object-cover"
        onError={() => illustrative ? setDemoFailed(true) : setFailed(true)} />
      {illustrative && <span className="absolute bottom-2 left-2 right-2 w-fit rounded bg-slate-900/85 px-2 py-1 text-[10px] font-medium text-white">Illustrative photo · not this property</span>}
    </div>
  );
  return (
    <div className={cx("flex h-full w-full flex-col items-center justify-center bg-gradient-to-br", TINT[type], className)}>
      <CategoryIcon type={type} className="h-12 w-12 opacity-80" />
      <span className="mt-1.5 text-[11px] font-medium opacity-60">No photo provided</span>
    </div>
  );
}
