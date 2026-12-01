import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const source = fs.readFileSync(new URL("../js/juego.js", import.meta.url), "utf8");
// Exponer los consumidores reales dentro del entorno de prueba, sin añadir API de prueba al producto.
const exposed = source.replace("    montar: function (ctx) {", `
    setContext: function (ctx) { CTX = ctx; },
    payload: payloadNc,
    montar: function (ctx) {`);
const context = {document: {addEventListener() {}}, t: key => key,
  tr: value => typeof value === "object" ? value.es : value};
vm.runInNewContext(exposed, context);
const ficha = {
  habilidades: {"18010000": {nivel: 10, aprendida: true, cat: "activa"},
    "18750000": {nivel: 7, aprendida: true, cat: "pasiva"},
    "18120000": {nivel: 3, aprendida: true, cat: "activa"}},
  bonus: {"18010000": 1, "18750000": 2}, bonus_equipo: {"18120000": 2}, equipo: []
};
context.Juego.setContext({B: {personaje: {nombre: "Prueba", ficha}}, CAT: {habilidades: []}});
const output = context.Juego.payload();
for (const [sid, total, base, dae, armor] of [["18010000", 10, 9, 1, 0], ["18750000", 7, 5, 2, 0], ["18120000", 3, 1, 0, 2]]) {
  const skill = output.ficha.habilidades[sid];
  assert.equal(skill.nivel, total);
  assert.equal(skill.hab, base);
  assert.equal(skill.daevanion, dae);
  assert.equal(skill.armadura, armor);
  assert.equal(skill.nivel, skill.hab + skill.daevanion + skill.armadura);
}
assert.equal(output.ficha.configuraciones_habilidad.indice_publicado, null);
assert.equal(output.ficha.configuraciones_habilidad.cantidad_publicada, 1);

const i18n = fs.readFileSync(new URL("../js/i18n.js", import.meta.url), "utf8");
const end = i18n.indexOf("\nvar CLASES_INFO");
const texts = vm.runInNewContext(i18n.slice(0, end) + "\nTEXTOS;");
for (const lang of ["es", "en", "fr", "de", "pt", "ru", "ko", "ja"]) {
  assert.ok(texts["juego.configuracion_publicada"][lang]);
  assert.ok(texts["juego.json_nivel"][lang].includes("skillLevel"));
}
console.log("Exportación NC: niveles, equipo, Daevanion y configuración no identificada correctos.");
