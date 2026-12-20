const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');

test('la guía enlaza plantillas descargables para ambos tipos de carga', () => {
  for (const [type, filename] of [
    ['factores', 'factores.csv'],
    ['montos', 'montos.csv']
  ]) {
    assert.match(
      html,
      new RegExp(`href="plantillas/${type}\\.csv" download="plantilla_${type}\\.csv"`)
    );
    assert.ok(fs.existsSync(path.join(__dirname, '..', 'plantillas', filename)));
  }
});
