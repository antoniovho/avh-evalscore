import { spawn } from "node:child_process";
import { setTimeout } from "node:timers/promises";
import { fileURLToPath } from "node:url";

// Every demo uses the same local subject (120 API requests/minute).
// Leave a full rate-limit window between flows; each child retains its write guard.
const flows = ["local", "experiments", "prompts", "reliability", "traces"];
for (const [index, flow] of flows.entries()) {
  if (index) {
    console.log("Waiting 61 seconds for the local API rate-limit window.");
    await setTimeout(61000);
  }
  console.log(`Checking live flow: ${flow}`);
  await new Promise((resolve, reject) => {
    const child = spawn(
      process.execPath,
      [fileURLToPath(new URL(`smoke-${flow}.mjs`, import.meta.url))],
      {
        stdio: "inherit",
        env: process.env,
      },
    );
    child.once("error", reject);
    child.once("exit", (code, signal) => {
      if (code === 0) resolve();
      else reject(new Error(`${flow} failed (${signal ?? code}). Remaining flows were not run.`));
    });
  });
}
