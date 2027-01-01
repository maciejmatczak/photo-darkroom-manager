// Writes server/types.ts from the API's own description, so that Python stays
// the one source of the shapes. With --check it writes nothing and fails when
// the committed file is out of date.

import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";

import { compile } from "json-schema-to-typescript";

const TYPES = new URL("../server/types.ts", import.meta.url);
const DESCRIBE =
  "import json; from photo_darkroom_manager.server import describe_api; " +
  "print(json.dumps(describe_api()))";

const description = JSON.parse(
  execFileSync("uv", ["run", "python", "-c", DESCRIBE], { encoding: "utf8" }),
);
const schemas = description.components.schemas;

// A title on a property would become a type of its own; a default says
// nothing about a reply.
for (const schema of Object.values(schemas)) {
  for (const property of Object.values(schema.properties ?? {})) {
    delete property.title;
    delete property.default;
  }
}

const written = await compile(
  JSON.parse(
    JSON.stringify({ $defs: schemas }).replaceAll(
      "#/components/schemas/",
      "#/$defs/",
    ),
  ),
  "Api",
  {
    // Without this every object would accept any field, hiding a renamed one.
    additionalProperties: false,
    unreachableDefinitions: true,
    bannerComment:
      "// Generated from the server's API by `npm run types`; do not edit.",
  },
);
// The compiler also writes a type for the root, which holds only the others.
const types = written.replace(/export type Api = unknown;\n/, "");

if (process.argv.includes("--check")) {
  const committed = readFileSync(TYPES, "utf8").replaceAll("\r\n", "\n");
  if (committed !== types) {
    console.error("server/types.ts is out of date. Run: npm run types");
    process.exit(1);
  }
} else {
  writeFileSync(TYPES, types);
}
