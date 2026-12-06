/** Layering for the frontend. See docs/rules.md for the reasoning.
 *  components -> hooks -> services -> (lib, types). lib and types are leaves. */
const prod = { pathNot: "__tests__|\\.test\\.|^src/test/" };

module.exports = {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      from: {},
      to: { circular: true },
    },
    {
      name: "types-and-lib-are-leaves",
      comment: "Pure code: lib and types never reach up into components, hooks or services.",
      severity: "error",
      from: { path: "^src/(lib|types)/", ...prod },
      to: { path: "^src/(components|hooks|services)/" },
    },
    {
      name: "services-below-hooks",
      comment: "The API client knows nothing about React.",
      severity: "error",
      from: { path: "^src/services/", ...prod },
      to: { path: "^src/(components|hooks)/" },
    },
    {
      name: "hooks-below-components",
      severity: "error",
      from: { path: "^src/hooks/", ...prod },
      to: { path: "^src/components/" },
    },
    {
      name: "components-use-hooks-not-services",
      comment: "Components get server data through a hook, never from the client directly.",
      severity: "error",
      from: { path: "^src/components/", ...prod },
      to: { path: "^src/services/" },
    },
    {
      name: "ui-primitives-are-leaves",
      comment: "components/ui holds generic primitives; it must not know about QR components.",
      severity: "error",
      from: { path: "^src/components/ui/" },
      to: { path: "^src/components/(?!ui/)" },
    },
    {
      name: "network-only-in-services",
      comment: "axios is imported only by the API client.",
      severity: "error",
      from: { path: "^src/", pathNot: "^src/services/" },
      to: { dependencyTypes: ["npm"], path: "^node_modules/axios" },
    },
    {
      name: "production-code-does-not-import-tests",
      severity: "error",
      from: { ...prod },
      to: { path: "__tests__|\\.test\\.|^src/test/" },
    },
  ],
  options: {
    tsConfig: { fileName: "tsconfig.json" },
    doNotFollow: { path: "node_modules" },
    exclude: { path: "\\.d\\.ts$" },
  },
};
