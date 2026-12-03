import { describe, expect, it } from "vitest";
import { existsSync } from "node:fs";
import { join } from "node:path";
import sources from "../../public/demo-properties/sources.json";
import { demoImages, isDemoImage } from "./demo-images";
import type { PropertyType } from "./types";

describe("bundled property demo photos", () => {
  it("ships every catalogued photo locally", () => {
    expect(sources.length).toBeGreaterThanOrEqual(25);
    for (const photo of sources) expect(existsSync(join(process.cwd(), "public", photo.file))).toBe(true);
  });

  it("keeps cover and gallery choices stable and varied for every property type", () => {
    const types: PropertyType[] = ["residential_plot", "commercial_plot", "agricultural_land", "independent_house", "commercial_building"];
    for (const type of types) {
      const first = demoImages(type, "listing-1");
      expect(new Set(first).size).toBe(3);
      expect(demoImages(type, "listing-1")).toEqual(first);
      expect(new Set(Array.from({ length: 20 }, (_, i) => demoImages(type, `listing-${i}`)[0])).size).toBeGreaterThan(1);
    }
  });

  it("distinguishes uploaded images from the demo collection", () => {
    expect(isDemoImage(demoImages("independent_house")[0])).toBe(true);
    expect(isDemoImage("/media/properties/example/photo.jpg")).toBe(false);
    expect(isDemoImage(null)).toBe(false);
  });
});
