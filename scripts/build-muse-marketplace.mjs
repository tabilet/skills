import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { access, cp, mkdir, mkdtemp, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';

// Regenerate the committed Muse bundle under plugins/tabilet-skills/ from the
// local skills/ tree, like a generated dist/. Never edit the bundle copies by
// hand; edit skills/ and rerun this script. With --tarball, also build a
// deterministic release archive and SHA256SUMS under dist/.
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const bundle = join(root, 'plugins', 'tabilet-skills');
const version = JSON.parse(await readFile(join(root, '.claude-plugin', 'plugin.json'), 'utf8')).version;

async function assertNoSymlinks(dir) {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    if (entry.isSymbolicLink()) throw new Error(`Muse bundle rejects symlinks: ${join(dir, entry.name)}`);
    if (entry.isDirectory()) await assertNoSymlinks(join(dir, entry.name));
  }
}

const skillsDir = join(root, 'skills');
await assertNoSymlinks(skillsDir);
const skillNames = (await readdir(skillsDir, { withFileTypes: true }))
  .filter(entry => entry.isDirectory()).map(entry => entry.name).sort();
for (const name of skillNames) {
  await access(join(skillsDir, name, 'SKILL.md'));
}

await rm(join(bundle, 'skills'), { recursive: true, force: true });
await cp(skillsDir, join(bundle, 'skills'), { recursive: true });
const manifest = {
  schemaVersion: 1,
  name: 'tabilet-skills',
  displayName: 'Tabilet Skills',
  version,
  description: 'Seven shared memory-bank skills from tabilet/skills: archive, init, upgrade, propose, reconcile, next, and goal. Skills only; no dashboard.',
  compat: { source: 'native', manifestDir: '.muse-plugin' },
  capabilities: { skills: skillNames.map(name => ({ id: name, path: `skills/${name}/SKILL.md`, enabledDefault: true })) },
};
await mkdir(join(bundle, '.muse-plugin'), { recursive: true });
await writeFile(join(bundle, '.muse-plugin', 'plugin.json'), JSON.stringify(manifest, null, 2) + '\n');
console.log(`muse bundle ${version}: ${skillNames.length} skills`);

if (process.argv.includes('--tarball')) {
  const stage = await mkdtemp(join(tmpdir(), 'tabilet-muse-'));
  try {
    await cp(bundle, join(stage, 'tabilet-skills'), { recursive: true });
    const tar = execFileSync('tar', [
      '--sort=name', '--owner=0', '--group=0', '--numeric-owner', '--mtime=@0',
      '-cf', '-', '-C', stage, 'tabilet-skills',
    ], { maxBuffer: 64 * 1024 * 1024 });
    const data = gzipSync(tar, { mtime: 0 });
    const dist = join(root, 'dist');
    await mkdir(dist, { recursive: true });
    const name = `tabilet-skills-${version}.tgz`;
    await writeFile(join(dist, name), data);
    // Unversioned copy so releases/latest/download/tabilet-skills.tgz always
    // resolves to the newest release; the versioned name stays the pin.
    await writeFile(join(dist, 'tabilet-skills.tgz'), data);
    const sum = createHash('sha256').update(data).digest('hex');
    await writeFile(join(dist, 'SHA256SUMS'), `${sum}  ${name}\n${sum}  tabilet-skills.tgz\n`);
    console.log(`tarball dist/${name} sha256:${sum}`);
  } finally {
    await rm(stage, { recursive: true, force: true });
  }
}
