export type IconKey =
  | "overview"
  | "leads"
  | "pipeline"
  | "companies"
  | "contacts"
  | "calls"
  | "voice"
  | "knowledge"
  | "analytics"
  | "settings";

export interface NavigationItem {
  label: string;
  href: string;
  icon: IconKey;
  /** True only for screens that exist in this milestone. */
  implemented: boolean;
}

export const navigation: readonly NavigationItem[] = [
  { label: "Overview", href: "/", icon: "overview", implemented: true },
  { label: "Leads", href: "/leads", icon: "leads", implemented: true },
  { label: "Pipeline", href: "/pipeline", icon: "pipeline", implemented: true },
  { label: "Companies", href: "/companies", icon: "companies", implemented: true },
  { label: "Contacts", href: "/contacts", icon: "contacts", implemented: true },
  { label: "Calls", href: "/calls", icon: "calls", implemented: false },
  { label: "Voice test", href: "/voice", icon: "voice", implemented: true },
  {
    label: "Knowledge Base",
    href: "/knowledge",
    icon: "knowledge",
    implemented: true,
  },
  { label: "Analytics", href: "/analytics", icon: "analytics", implemented: false },
  { label: "Settings", href: "/settings", icon: "settings", implemented: false },
];

export const pageTitles: Record<string, string> = {
  "/": "Overview",
  "/leads": "Leads",
  "/pipeline": "Pipeline",
  "/companies": "Companies",
  "/contacts": "Contacts",
  "/voice": "Voice test",
  "/knowledge": "Knowledge Base",
};
