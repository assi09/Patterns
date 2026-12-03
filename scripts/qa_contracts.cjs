// Validate captured real API responses against mobile/src/api/types.ts.
// Run with TypeScript from the mobile build image; generated payload source stays in data/.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { parseArgs } = require('node:util');
const ts = require('typescript');
const root = path.resolve(__dirname, '..');
const { values } = parseArgs({ options: { types: { type: 'string' }, input: { type: 'string' }, candidate: { type: 'string' } } });
if (values.input && !/^[0-9a-f]{40}$/.test(values.candidate || '')) {
  throw new Error('A custom input requires its full capture --candidate revision');
}
const input = values.input ? path.resolve(values.input) : path.join(root, 'data/qa-2026-11-28/contracts-input.json');
const candidate = values.input ? values.candidate : '4eea6c0d2952806ac6815be98b60784476953c07';
const rows = JSON.parse(fs.readFileSync(input));
const folder = path.join(path.dirname(input), 'contracts', new Date().toISOString().replace(/[:.]/g, '-'));
fs.mkdirSync(folder, { recursive: true });
fs.chmodSync(folder, 0o700);
const types = values.types ? path.resolve(values.types) : path.join(root, 'mobile/src/api/types.ts');
const files = rows.map((row, index) => {
  if (!/^[A-Za-z][A-Za-z0-9]*(\[\])?$/.test(row.type)) throw new Error('Invalid contract type');
  const file = path.join(folder, `case_${index}.ts`);
  const relative = path.relative(folder, types).replace(/\\/g, '/').replace(/\.ts$/, '');
  const local = ['ApiErrorBody', 'TeamHrResponse'].includes(row.type);
  const source = [
    `import type * as Api from ${JSON.stringify(relative)};`,
    'type ApiErrorBody = { error: { code: string; message: string } };',
    "type TeamHrResponse = Awaited<ReturnType<Api.ApiClient['setTeamHr']>>;",
    // Required fields and enum values are checked; harmless additive fields remain compatible.
    `function accept<T extends ${local ? row.type : `Api.${row.type}`}>(value: T): void { void value; }`,
    `accept(${JSON.stringify(row.data)});`,
  ].join('\n');
  fs.writeFileSync(file, source, { mode: 0o600 });
  return file;
});
const program = ts.createProgram(files, { strict: true, noEmit: true, skipLibCheck: true, types: [],
  target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext,
  moduleResolution: ts.ModuleResolutionKind.Bundler });
const byFile = new Map(files.map(file => [file, []]));
const globalErrors = [];
for (const diagnostic of ts.getPreEmitDiagnostics(program)) {
  const record = { code: diagnostic.code, message: ts.flattenDiagnosticMessageText(diagnostic.messageText, '\n') };
  if (diagnostic.file && byFile.has(diagnostic.file.fileName)) byFile.get(diagnostic.file.fileName).push(record);
  else globalErrors.push(record);
}
const cases = rows.map((row, index) => {
  const errors = byFile.get(files[index]);
  const violations = [];
  if (row.type === 'ReceivedCheckin[]') {
    const allowed = new Set(['id', 'person', 'team', 'sentAt', 'mine', 'others', 'note']);
    for (const item of row.data) {
      if (Object.keys(item).some(key => !allowed.has(key))) violations.push('unexpected recipient field');
    }
  }
  return { label: row.label, group: row.group, type: row.type,
    status: errors.length || violations.length || globalErrors.length ? 'fail' : 'pass',
    diagnosticCodes: errors.map(error => error.code), violations };
});
const groups = [...new Set(cases.map(row => row.group))].sort();
const required = Array.from({ length: 11 }, (_, i) => `CONTRACT-${String(i + 1).padStart(2, '0')}`);
const missing = required.filter(group => !groups.includes(group));
const result = { captureCandidate: candidate, inputsSha256: crypto.createHash('sha256').update(fs.readFileSync(input)).digest('hex'), date: new Date().toISOString(),
  typescript: ts.version, typesSha256: crypto.createHash('sha256').update(fs.readFileSync(types)).digest('hex'),
  payloads: rows.length, groups, missing, globalDiagnosticCodes: globalErrors.map(error => error.code), cases,
  pass: !missing.length && !globalErrors.length && cases.every(row => row.status === 'pass') };
// Diagnostic messages may repeat a synthetic credential from a literal; keep them private.
fs.writeFileSync(path.join(folder, 'diagnostics.json'), JSON.stringify({ global: globalErrors,
  files: [...byFile.entries()].filter(([, errors]) => errors.length) }, null, 2), { mode: 0o600 });
fs.writeFileSync(path.join(folder, 'summary.json'), JSON.stringify(result, null, 2) + '\n');
console.log(JSON.stringify({ payloads: rows.length, groups: groups.length,
  passed: cases.filter(row => row.status === 'pass').length,
  failed: cases.filter(row => row.status === 'fail').map(row => row.label), missing, pass: result.pass }));
process.exitCode = result.pass ? 0 : 1;
