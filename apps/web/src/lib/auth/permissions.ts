/**
 * Frontend permission map.
 *
 * Used only to hide navigation and controls the user cannot use. The backend
 * enforces every permission independently; this map must never be treated as
 * authorization.
 */

import type { OrganizationRole } from "@/lib/api/auth";

export type Permission =
  | "organization:read"
  | "organization:update"
  | "members:read"
  | "members:create"
  | "members:update"
  | "members:remove"
  | "members:manage_roles"
  | "sales:read"
  | "sales:update"
  | "sales:assign"
  | "sales:delete"
  | "calls:read"
  | "calls:takeover"
  | "knowledge:read"
  | "knowledge:manage"
  | "analytics:read"
  | "settings:manage"
  | "ownership:transfer";

const OWNER: readonly Permission[] = [
  "organization:read",
  "organization:update",
  "members:read",
  "members:create",
  "members:update",
  "members:remove",
  "members:manage_roles",
  "sales:read",
  "sales:update",
  "sales:assign",
  "sales:delete",
  "calls:read",
  "calls:takeover",
  "knowledge:read",
  "knowledge:manage",
  "analytics:read",
  "settings:manage",
  "ownership:transfer",
];

const ADMIN: readonly Permission[] = OWNER.filter(
  (permission) => permission !== "ownership:transfer",
);

const MANAGER: readonly Permission[] = [
  "organization:read",
  "members:read",
  "sales:read",
  "sales:update",
  "sales:assign",
  "sales:delete",
  "calls:read",
  "calls:takeover",
  "knowledge:read",
  "knowledge:manage",
  "analytics:read",
];

const REPRESENTATIVE: readonly Permission[] = [
  "organization:read",
  "sales:read",
  "sales:update",
  "calls:read",
  "calls:takeover",
  "knowledge:read",
];

export const ROLE_PERMISSIONS: Record<OrganizationRole, ReadonlySet<Permission>> = {
  owner: new Set(OWNER),
  admin: new Set(ADMIN),
  manager: new Set(MANAGER),
  representative: new Set(REPRESENTATIVE),
};

export function can(
  role: OrganizationRole | null | undefined,
  permission: Permission,
): boolean {
  if (!role) {
    return false;
  }
  return ROLE_PERMISSIONS[role]?.has(permission) ?? false;
}
