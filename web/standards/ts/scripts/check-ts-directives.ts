// Fails on TypeScript directives that switch type checking off. Biome's noTsIgnore covers
// the ignore directive; plugins can't match comments, so the rest is checked here.
// Run from the project root.
import { readdir, readFile } from 'node:fs/promises';
import path from 'node:path';

const ROOT = process.cwd();
const SKIP = new Set(['.git', 'node_modules']);
const EXTENSIONS = new Set(['.ts', '.tsx', '.mts', '.cts', '.js', '.mjs', '.cjs']);
// Written so that this file never matches itself: it is scanned like any other.
const FORBIDDEN = /@ts-(expect-error|nocheck)\b/u;

const listFiles = async (dir: string): Promise<string[]> => {
  const entries = await readdir(dir, { withFileTypes: true });
  const nested = await Promise.all(
    entries.map((entry): Promise<string[]> => {
      const full = path.join(dir, entry.name);
      if (SKIP.has(entry.name)) {
        return Promise.resolve([]);
      }
      if (entry.isDirectory()) {
        return listFiles(full);
      }
      return Promise.resolve(EXTENSIONS.has(path.extname(entry.name)) ? [full] : []);
    }),
  );
  return nested.flat();
};

const files = await listFiles(ROOT);
const contents = await Promise.all(files.map((file) => readFile(file, 'utf8')));
const findings: string[] = [];
for (const [fileIndex, file] of files.entries()) {
  for (const [index, line] of (contents[fileIndex] ?? '').split('\n').entries()) {
    if (FORBIDDEN.test(line)) {
      findings.push(`${path.relative(ROOT, file)}:${index + 1}: ${line.trim()}`);
    }
  }
}

if (findings.length > 0) {
  console.error('Forbidden TypeScript directives (ts-expect-error / ts-nocheck):');
  for (const finding of findings) {
    console.error(`  ${finding}`);
  }
  process.exit(1);
}
console.log('No forbidden TypeScript directives.');
