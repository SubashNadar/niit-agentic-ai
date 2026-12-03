// specs/004-graphite-workspace-redesign FR-016: the one real, per-device appearance
// preference this theme ships (the color palette itself is fixed, per the earlier
// "one theme for every visitor" decision — see globals.css's header comment).
const STORAGE_KEY = "researchhub_body_font";
export type BodyFont = "sans" | "mono";

export function getBodyFont(): BodyFont {
  if (typeof window === "undefined") return "sans";
  return window.localStorage.getItem(STORAGE_KEY) === "mono" ? "mono" : "sans";
}

export function applyBodyFont(font: BodyFont): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, font);
  document.documentElement.setAttribute("data-body-font", font);
}
