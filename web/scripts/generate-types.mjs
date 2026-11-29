import { compileFromFile } from 'json-schema-to-typescript';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const schemasDir = path.resolve(__dirname, '../../contracts/schemas');
const fixturesSrcDir = path.resolve(__dirname, '../../contracts/fixtures');
const outDir = path.resolve(__dirname, '../src/types/generated');
const fixturesOutDir = path.resolve(__dirname, '../src/mocks/fixtures');

async function main() {
  await fs.mkdir(outDir, { recursive: true });
  const entries = (await fs.readdir(schemasDir))
    .filter((file) => file.endsWith('.schema.json'))
    .sort();

  const exportedNames = [];
  const indexLines = [
    '/* eslint-disable */',
    '// Auto-generated from contracts/schemas/*.schema.json. Do not edit by hand.',
    '',
  ];

  for (const file of entries) {
    const baseName = file.replace(/\.schema\.json$/, '');
    const schemaPath = path.join(schemasDir, file);
    const ts = await compileFromFile(schemaPath, {
      bannerComment:
        '/* eslint-disable */\n// Auto-generated from contracts/schemas/' +
        file +
        '. Do not edit by hand.',
      style: { singleQuote: true },
      additionalProperties: false,
      strictIndexSignatures: false,
    });
    const outFile = path.join(outDir, `${baseName}.ts`);
    await fs.writeFile(outFile, ts, 'utf8');
    exportedNames.push(baseName);
  }

  // Re-export primary types cleanly without duplicate symbol collisions across schemas
  const symbolMap = {
    AuditEvent: ['AuditEvent', 'Actor', 'Role'],
    ClassificationResult: [
      'ClassificationResult',
      'DecisionResult',
      'DecisionStatus',
      'DutyEstimate',
      'ExtraDuty',
      'Gate',
      'LegalRef',
      'Method',
      'RulingRef',
    ],
    DecisionNodeSpec: ['DecisionNodeSpec'],
    EvalCase: ['EvalCase'],
    EvalReport: ['EvalReport'],
    Draft: ['Draft'],
    FactSet: ['FactSet', 'Fact', 'FactConflict', 'SourceSpan'],
    RegisterEntry: ['RegisterEntry'],
    SourceDocument: ['SourceDocument', 'DocKind'],
  };

  for (const name of exportedNames) {
    const symbols = symbolMap[name];
    if (symbols && symbols.length > 0) {
      indexLines.push(`export type { ${symbols.join(', ')} } from './${name}';`);
    } else {
      indexLines.push(`export * from './${name}';`);
    }
  }

  indexLines.push('');
  await fs.writeFile(path.join(outDir, 'index.ts'), indexLines.join('\n'), 'utf8');

  // Sync canonical contract fixtures into web/src/mocks/fixtures/ (read-only mirror)
  await fs.mkdir(fixturesOutDir, { recursive: true });
  const fixtureFiles = (await fs.readdir(fixturesSrcDir))
    .filter((file) => file.endsWith('.json'))
    .sort();
  for (const file of fixtureFiles) {
    await fs.copyFile(path.join(fixturesSrcDir, file), path.join(fixturesOutDir, file));
  }

  console.log(
    `Generated ${exportedNames.length} TypeScript contract files and synced ${fixtureFiles.length} fixtures.`
  );
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
