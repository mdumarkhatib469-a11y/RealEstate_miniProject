import sources from "../../public/demo-properties/sources.json";
import type { PropertyType } from "./types";

const CATEGORIES: Record<PropertyType, string> = {
  residential_plot: "land",
  commercial_plot: "land",
  agricultural_land: "farmland",
  independent_house: "houses",
  commercial_building: "offices",
};

/** Stable per-listing selection keeps cards and detail galleries in agreement. */
export function demoImages(type: PropertyType, propertyId: string = type, count = 3): string[] {
  const pool = sources.filter((photo) => photo.category === CATEGORIES[type]);
  let hash = 0;
  for (const character of propertyId) hash = (Math.imul(hash, 31) + character.charCodeAt(0)) >>> 0;
  return Array.from({ length: Math.min(Math.max(0, count), pool.length) }, (_, index) =>
    pool[(hash + index) % pool.length].file);
}

export function isDemoImage(path: string | null | undefined): boolean {
  return Boolean(path?.startsWith("/demo-properties/"));
}
