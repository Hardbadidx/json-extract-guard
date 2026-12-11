// Reads JSON lines {id, kind, text} on stdin, writes {id, result} lines produced by the browser version.
const EG = require("../docs/extractguard.js");
const lines = require("fs").readFileSync(0, "utf8").split("\n").filter(Boolean);
for (const ln of lines) {
  const d = JSON.parse(ln);
  process.stdout.write(JSON.stringify({ id: d.id, result: EG.run(d.text, d.kind), auto: EG.run(d.text) }) + "\n");
}
