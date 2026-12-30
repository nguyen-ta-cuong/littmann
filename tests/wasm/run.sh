#!/bin/sh
# Builds the engine as WebAssembly and for this Mac, and compares what both say about the same made-up builds.
#
#   tests/wasm/run.sh
#
# It takes wasm-ld (`brew install lld`) and Node. The module may import nothing but a way to print and a way to end: whatever
# else it asked for would be something of a computer that `core` has reached for.
set -eu
cd "$(dirname "$0")/../.."
# Both builds take a minute or two, and Node only comes after them.
command -v node > /dev/null || { echo "tests/wasm/run.sh: this takes Node" >&2; exit 1; }
mkdir -p build
blood build wasm.main -o build/native
blood build wasm.main --target wasm32-wasip1 -o build/core.wasm
node --no-warnings --input-type=module -e '
import { readFile } from "node:fs/promises"
import { WASI } from "node:wasi"
const wasi = new WASI({ version: "preview1", returnOnExit: true })
const module = await WebAssembly.compile(await readFile("build/core.wasm"))
const wants = WebAssembly.Module.imports(module).map(x => x.name).filter(x => x !== "fd_write" && x !== "proc_exit")
if (wants.length) { console.error(`the engine asks its host for ${wants.join(", ")}`); process.exit(1) }
process.exitCode = wasi.start(await WebAssembly.instantiate(module, wasi.getImportObject()))
' > build/wasm.txt
build/native > build/native.txt
cmp build/native.txt build/wasm.txt
echo "the same $(wc -c < build/wasm.txt | tr -d ' ') bytes"
