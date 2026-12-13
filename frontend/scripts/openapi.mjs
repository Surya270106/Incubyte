import { createClient } from "@hey-api/openapi-ts";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, readdirSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import config from "../openapi-ts.config.mjs";

const frontendRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "..",
);
const repositoryRoot = path.resolve(frontendRoot, "..");
const exporter = path.join(repositoryRoot, "scripts", "export_openapi.py");
const specFile = path.join(frontendRoot, "openapi.json");
const generatedDirectory = path.join(
  frontendRoot,
  "src",
  "lib",
  "api",
  "generated",
);

function invokePython(args) {
  const candidates = process.env.PYTHON
    ? [[process.env.PYTHON, []]]
    : process.platform === "win32"
      ? [
          [path.join(repositoryRoot, ".venv", "Scripts", "python.exe"), []],
          ["py", ["-3"]],
          ["python", []],
        ]
      : [
          [path.join(repositoryRoot, ".venv", "bin", "python"), []],
          ["python3", []],
          ["python", []],
        ];

  for (const [executable, prefix] of candidates) {
    const result = spawnSync(executable, [...prefix, exporter, ...args], {
      cwd: repositoryRoot,
      encoding: "utf8",
      env: {
        ...process.env,
        PYTHONPATH: [BACKEND_DIR, process.env.PYTHONPATH]
          .filter(Boolean)
          .join(path.delimiter),
      },
      stdio: "inherit",
    });
    if (!result.error) return result.status ?? 1;
    if (result.error.code !== "ENOENT") {
      process.stderr.write(`${result.error.message}\n`);
      return 1;
    }
  }

  process.stderr.write(
    "Python was not found. Set PYTHON to the backend virtualenv executable.\n",
  );
  return 1;
}

const BACKEND_DIR = path.join(repositoryRoot, "backend");

function walk(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const absolute = path.join(directory, entry.name);
    return entry.isDirectory()
      ? walk(absolute)
      : [
          {
            relative: path
              .relative(directory, absolute)
              .replaceAll(path.sep, "/"),
            absolute,
          },
        ];
  });
}

async function generate(outputPath = generatedDirectory) {
  process.chdir(frontendRoot);
  await createClient({
    ...config,
    output: { ...config.output, path: outputPath, clean: true },
  });
}

async function main() {
  const command = process.argv[2];
  if (command === "generate") {
    if (invokePython(["--write", specFile]) !== 0) process.exit(1);
    await generate(generatedDirectory);
    return;
  }

  if (command !== "check") {
    throw new Error("Use `npm run api:generate` or `npm run api:check`.");
  }
  if (invokePython(["--check", specFile]) !== 0) process.exit(1);

  const temporaryRoot = mkdtempSync(
    path.join(os.tmpdir(), "incubyte-openapi-"),
  );
  const temporaryOutput = path.join(temporaryRoot, "generated");
  try {
    await generate(temporaryOutput);
    const current = walk(generatedDirectory);
    const regenerated = walk(temporaryOutput);
    const currentByName = new Map(
      current.map(({ relative, absolute }) => [
        relative,
        readFileSync(absolute),
      ]),
    );
    const regeneratedByName = new Map(
      regenerated.map(({ relative, absolute }) => [
        relative,
        readFileSync(absolute),
      ]),
    );
    const names = new Set([
      ...currentByName.keys(),
      ...regeneratedByName.keys(),
    ]);
    const differences = [...names].filter(
      (name) =>
        !currentByName.has(name) ||
        !regeneratedByName.has(name) ||
        !currentByName.get(name).equals(regeneratedByName.get(name)),
    );
    if (differences.length) {
      process.stderr.write(
        `Generated OpenAPI client is stale: ${differences.join(", ")}\n`,
      );
      process.exitCode = 1;
    } else {
      process.stdout.write(
        "Generated OpenAPI client matches the pinned generator and current schema.\n",
      );
    }
  } finally {
    rmSync(temporaryRoot, { recursive: true, force: true });
  }
}

main().catch((error) => {
  process.stderr.write(
    `${error instanceof Error ? error.message : "OpenAPI generation failed."}\n`,
  );
  process.exitCode = 1;
});
