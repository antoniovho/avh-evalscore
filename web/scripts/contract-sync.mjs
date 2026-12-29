import { createHash } from "node:crypto";
import { mkdir, readFile, rename, writeFile } from "node:fs/promises";

const root = new URL("../", import.meta.url);
const pin = JSON.parse(await readFile(new URL("contract.json", root), "utf8"));
const target = new URL("contracts/openapi.yml", root);
const verifyOnly = process.argv.includes("--verify");
let content;
if (verifyOnly) {
  content = await readFile(target);
} else {
  const response = await fetch(pin.url, { signal: AbortSignal.timeout(60_000) });
  if (!response.ok) throw new Error(`Contract download failed (${response.status})`);
  content = Buffer.from(await response.arrayBuffer());
}
const digest = createHash("sha256").update(content).digest("hex");
if (digest !== pin.sha256) throw new Error("Contract checksum mismatch; existing bundle preserved");
if (!verifyOnly) {
  await mkdir(new URL("contracts/", root), { recursive: true });
  const temporary = new URL("contracts/openapi.yml.tmp", root);
  await writeFile(temporary, content);
  await rename(temporary, target);
}
console.log(`Contract ${pin.version}: checksum verified${verifyOnly ? "" : " and synchronized"}`);
