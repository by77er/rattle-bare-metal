// Prints what the model decodes each number of standard input to. An argument `it` or `last` puts
// them inside an IT block, or at its end.
const m = require('../out/decode.js');
const T = new m.C['std.Bool.true'](), Z = new m.C['std.Bool.false']();
const decode = m.G['Tests.Decoding.decode_any']();
const place = process.argv[2];
const inside = place ? T : Z, last = place === 'last' ? T : Z;
const out = [];
for (const line of require('fs').readFileSync(0, 'utf8').split('\n')) {
  if (!line) continue;
  const w = parseInt(line, 16);
  out.push(line + '\t' + m.show(decode(inside)(last)(line.length > 4 ? T : Z)(w)));
}
process.stdout.write(out.join('\n') + '\n');
