// Rewrites the Claude Code webview so Enter on a highlighted slash-menu row completes the
// command name unless the typed query already spells out that command (or one of its aliases).
//
// Stock behaviour, in the composer's onCommandSelect(command, isTab):
//   else if (isSlashLabel && (isTab || textBeforeSlash.trim().length > 0)) { complete }
//   else { run the command }
// so Enter with the slash at the start of the message runs the command at once. The patch adds
// "|| the query is not the command's full name" to that condition.
const fs = require('fs');
const path = require('path');

const MARKER = '/*slash-enter-patch*/';
const BACKUP = 'index.js.slash-enter-orig';

const TARGET =
  /(function [\w$]+\(([\w$]+),([\w$]+)\)\{if\(\2\.keepMenuOpen\)[\s\S]{0,800}?else if\([\w$]+&&\(\3\|\|[\w$]+\.substring\(0,([\w$]+)\.start\)\.trim\(\)\.length>0)(\)\)\{)/;

function patchSource(src) {
  if (src.includes(MARKER)) return { status: 'already' };
  const m = TARGET.exec(src);
  if (!m) return { status: 'nomatch' };
  const [, head, cmd, , query, tail] = m;
  const notExact =
    `||${MARKER}((q)=>{q=String(q||"").toLowerCase();` +
    `return q!==${cmd}.label.replace(/^\\//,"").toLowerCase()&&` +
    `!(${cmd}.aliases||[]).some((a)=>String(a).toLowerCase()===q)})(${query}.query)`;
  return { status: 'patched', src: src.slice(0, m.index) + head + notExact + tail + src.slice(m.index + m[0].length) };
}

function patchFile(file) {
  const src = fs.readFileSync(file, 'utf8');
  const r = patchSource(src);
  if (r.status !== 'patched') return r.status;
  const backup = path.join(path.dirname(file), BACKUP);
  if (!fs.existsSync(backup)) fs.writeFileSync(backup, src);
  const tmp = `${file}.${process.pid}.tmp`;
  fs.writeFileSync(tmp, r.src);
  fs.renameSync(tmp, file);
  return 'patched';
}

function restoreFile(file) {
  const backup = path.join(path.dirname(file), BACKUP);
  if (!fs.existsSync(backup)) return 'nobackup';
  fs.copyFileSync(backup, file);
  fs.unlinkSync(backup);
  return 'restored';
}

module.exports = { patchSource, patchFile, restoreFile, MARKER };

if (require.main === module) {
  const [cmd, file] = process.argv.slice(2);
  console.log(cmd === 'restore' ? restoreFile(file) : patchFile(file));
}
