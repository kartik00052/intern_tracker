import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const sourceRoots = ['src', 'public', 'index.html', 'vite.config.js', 'vercel.json'];
const codeExtensions = new Set(['.js', '.jsx', '.mjs', '.css']);
const scanExtensions = new Set(['.js', '.jsx', '.mjs', '.css', '.html', '.json', '.svg']);
const failures = [];
const checks = [];

function walk(relativePath) {
  const absolutePath = path.resolve(root, relativePath);
  if (!existsSync(absolutePath)) return [];
  if (statSync(absolutePath).isFile()) return [absolutePath];
  const files = [];
  for (const entry of readdirSync(absolutePath)) {
    if (entry === 'node_modules' || entry === 'dist') continue;
    files.push(...walk(path.join(relativePath, entry)));
  }
  return files;
}

const scanFiles = sourceRoots.flatMap((entry) => walk(entry)).filter((file) => scanExtensions.has(path.extname(file)));
const codeFiles = scanFiles.filter((file) => codeExtensions.has(path.extname(file)));
const codePaths = new Set(codeFiles);

for (const file of codeFiles) {
  const source = readFileSync(file, 'utf8');
  const importPattern = /(?:from\s*|import\s*|require\s*\(\s*|url\(\s*)['"]([^'"]+)['"]/g;
  for (const match of source.matchAll(importPattern)) {
    const specifier = match[1];
    if (!specifier.startsWith('.')) continue;
    const relativeToRoot = path.relative(root, file).replace(/\\/g, '/');
    if (!path.extname(specifier)) {
      failures.push(`${relativeToRoot}: relative import '${specifier}' must include an explicit extension`);
      continue;
    }
    const target = path.resolve(path.dirname(file), specifier);
    if (!codePaths.has(target) && !existsSync(target)) {
      const lower = target.toLowerCase();
      const caseMatches = [...codePaths].filter((candidate) => candidate.toLowerCase() === lower);
      const hint = caseMatches.length ? ` possible match: ${path.relative(root, caseMatches[0]).replace(/\\/g, '/')}` : '';
      failures.push(`${relativeToRoot}: unresolved import '${specifier}' → ${path.relative(root, target).replace(/\\/g, '/')}${hint}`);
    }
  }
}
checks.push(`relative-imports: checked ${codeFiles.length} code files`);

const unsafePattern = /(?:[A-Za-z]:\\|localhost|127\.0\.0\.1)/i;
for (const file of scanFiles) {
  const source = readFileSync(file, 'utf8');
  const lineMatches = source.split(/\r?\n/).flatMap((line, index) => (unsafePattern.test(line) ? [`${path.relative(root, file).replace(/\\/g, '/')}:${index + 1}`] : []));
  for (const location of lineMatches) failures.push(`${location}: contains a Windows absolute path or local URL`);
}
checks.push(`unsafe-paths: checked ${scanFiles.length} source files`);

const assetPattern = /(?:src|href)=["'](\/[^"'#?]+)|url\(\s*["']?(\/[^)"']+)/g;
for (const file of scanFiles) {
  const source = readFileSync(file, 'utf8');
  for (const match of source.matchAll(assetPattern)) {
    const reference = match[1] || match[2];
    if (reference.startsWith('//')) continue;
    const publicPath = path.resolve(root, 'public', `.${reference}`);
    const rootPath = path.resolve(root, `.${reference}`);
    if (!existsSync(publicPath) && !existsSync(rootPath)) {
      failures.push(`${path.relative(root, file).replace(/\\/g, '/')}: root-relative asset '${reference}' does not exist`);
    }
  }
}
checks.push('root-assets: checked root-relative src/href/url references');

const viteConfig = readFileSync(path.resolve(root, 'vite.config.js'), 'utf8');
if (/\bbase\s*:/.test(viteConfig)) failures.push('vite.config.js: hardcoded base is not allowed; use the default "/"');
checks.push('vite-base: confirmed no hardcoded base');

for (const check of checks) console.log(`PASS ${check}`);
if (failures.length) {
  for (const failure of failures) console.error(`FAIL ${failure}`);
  console.error(`check:paths failed with ${failures.length} issue(s)`);
  process.exit(1);
}
console.log('check:paths passed');
