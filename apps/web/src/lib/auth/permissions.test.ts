import { describe, expect, it } from "vitest";

import { can } from "./permissions";

describe("role permissions (frontend visibility only)", () => {
  it("grants owners every permission including ownership transfer", () => {
    expect(can("owner", "settings:manage")).toBe(true);
    expect(can("owner", "members:manage_roles")).toBe(true);
    expect(can("owner", "ownership:transfer")).toBe(true);
  });

  it("denies ownership transfer to admins but grants workspace management", () => {
    expect(can("admin", "settings:manage")).toBe(true);
    expect(can("admin", "members:create")).toBe(true);
    expect(can("admin", "ownership:transfer")).toBe(false);
  });

  it("restricts managers to sales operations", () => {
    expect(can("manager", "analytics:read")).toBe(true);
    expect(can("manager", "members:read")).toBe(true);
    expect(can("manager", "sales:assign")).toBe(true);
    expect(can("manager", "sales:delete")).toBe(true);
    expect(can("manager", "members:update")).toBe(false);
    expect(can("manager", "settings:manage")).toBe(false);
  });

  it("restricts representatives to assigned sales work", () => {
    expect(can("representative", "sales:read")).toBe(true);
    expect(can("representative", "sales:assign")).toBe(false);
    expect(can("representative", "sales:delete")).toBe(false);
    expect(can("representative", "calls:takeover")).toBe(true);
    expect(can("representative", "members:read")).toBe(false);
    expect(can("representative", "analytics:read")).toBe(false);
  });

  it("denies everything without a role", () => {
    expect(can(null, "organization:read")).toBe(false);
  });
});
