#!/usr/bin/env node
"use strict";

const fs = require("fs");
const path = require("path");

function parseArgs(argv) {
  const args = {
    input: null,
    output: null,
    langs: "eng",
    timeoutMs: 120000,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--input") args.input = argv[++i];
    else if (arg === "--output") args.output = argv[++i];
    else if (arg === "--langs") args.langs = argv[++i];
    else if (arg === "--timeout-ms") args.timeoutMs = Number(argv[++i]);
    else if (arg === "--help" || arg === "-h") {
      console.log("Usage: ocr_worker.js --input <image> --output <json> [--langs eng+deu]");
      process.exit(0);
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }
  if (!args.input || !args.output) {
    throw new Error("--input and --output are required");
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const started = Date.now();
  const result = {
    input: path.resolve(args.input),
    langs: args.langs,
    status: "error",
    text: "",
    confidence: null,
    error: null,
    elapsed_ms: null,
  };

  try {
    if (!fs.existsSync(args.input)) {
      throw new Error(`Input does not exist: ${args.input}`);
    }
    const tesseract = require("tesseract.js");
    const worker = await tesseract.createWorker(args.langs);
    const timeout = new Promise((_, reject) => {
      setTimeout(() => reject(new Error(`OCR timed out after ${args.timeoutMs} ms`)), args.timeoutMs);
    });
    const recognized = await Promise.race([worker.recognize(args.input), timeout]);
    await worker.terminate();
    result.status = "ok";
    result.text = recognized.data.text || "";
    result.confidence = typeof recognized.data.confidence === "number" ? recognized.data.confidence : null;
  } catch (error) {
    result.status = "error";
    result.error = error && error.message ? error.message : String(error);
  } finally {
    result.elapsed_ms = Date.now() - started;
    fs.mkdirSync(path.dirname(args.output), { recursive: true });
    fs.writeFileSync(args.output, JSON.stringify(result, null, 2) + "\n", "utf8");
  }

  process.exit(result.status === "ok" ? 0 : 1);
}

main().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
