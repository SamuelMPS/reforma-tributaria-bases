// Casos-ouro das bases (NCM x LC 214, 1-25), manifesto/hash e
// integração de mercadoria. Sem rede: `node --test` na raiz.
// Ferramenta educacional; não é parecer fiscal (README/NOTICE).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadBases } from '../src/bases.mjs';

const DATA = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'data');
const ler = (f) => JSON.parse(fs.readFileSync(path.join(DATA, f), 'utf-8'));
const bases = loadBases();
const oficial = ler('bases/cclasstrib-it-2025.002-v1.71.json');
const vigentes = new Map(oficial.codigos.filter((c) => c.vigente).map((c) => [c.codigo, c]));

test('cClassTrib IT v1.71: contagens, proibidos e sentidos conferidos', () => {
  assert.equal(oficial.codigos.length, 173);
  assert.equal(vigentes.size, 170);
  assert.equal(oficial.csts.length, 18);
  for (const proibido of ['210001', '210002', '210003', '222002']) {
    assert.ok(!vigentes.has(proibido), `${proibido} não deveria existir`);
  }
  assert.match(vigentes.get('200052').nome, /profissões intelectuais/);
  assert.match(vigentes.get('200028').nome, /educação/);
  assert.match(vigentes.get('010001').nome, /FGTS/);
  assert.match(vigentes.get('011001').nome, /funerária/);
});

test('manifesto: hashes conferem e cobertura real declarada', () => {
  const v = bases.verificarManifesto();
  assert.equal(v.ok, true, JSON.stringify(v.divergencias));
  const s = bases.summary();
  assert.equal(s.ncmLc214.vinculos, 906);
  assert.equal(s.ncmLc214.prefixos, 444);
  assert.equal(s.ncmLc214.excecoes, 72);
  assert.equal(s.ncmLc214.quarentena, 2);
  assert.ok(s.ncmLc214.ncmVigentes > 10000);
});

// --- Casos-ouro NCM x LC 214 (plano, 25) -----------------------------
const consulta = (ncm, ctx = {}) => bases.consultarNcm(ncm, ctx);
const temMatch = (r, anexo, item) => r.matches.some((m) => m.anexo === anexo && String(m.item) === String(item));

test('casos-ouro 1-8: cesta, exceções, fralda x absorvente', () => {
  let r = consulta('10063021', { confirmadoItem: 'I-1' });
  assert.equal(r.selo, 'verde'); assert.equal(r.resultadoConfirmado.cClassTrib, '200003'); // 1 arroz
  r = consulta('09012100', { confirmadoItem: 'I-8' });
  assert.equal(r.resultadoConfirmado.cClassTrib, '200003'); // 2 café posição inteira
  r = consulta('19059090', { confirmadoItem: 'I-16' });
  assert.equal(r.resultadoConfirmado.cClassTrib, '200003'); // 3 pão francês zero
  r = consulta('19059010', { confirmadoItem: 'VII-12' });
  assert.equal(r.resultadoConfirmado.cClassTrib, '200034'); assert.equal(r.resultadoConfirmado.reducaoIbsPercent, 60); // pão de forma 60
  r = consulta('03044100'); // 4 salmonídeo fora do I-20
  assert.equal(r.selo, 'sem_match'); assert.ok(r.excluidosPorExcecao.some((e) => e.anexo === 'I'));
  r = consulta('02074300'); // 5 foie gras fora do I-19
  assert.equal(r.selo, 'sem_match');
  r = consulta('07095100'); // 6 cogumelo fora do XV-2 (exceção 07095)
  assert.ok(!temMatch(r, 'XV', 2)); assert.ok(temMatch(r, 'VII', 14));
  r = consulta('04072100', { confirmadoItem: 'XV-1' }); // 7 ovo zero
  assert.equal(r.resultadoConfirmado.cClassTrib, '200014');
  r = consulta('04071100', { destinacaoAgro: true, confirmadoItem: 'IX-16' }); // ovo fertilizado 60
  assert.equal(r.resultadoConfirmado.cClassTrib, '200038');
  r = consulta('96190000'); // 8 mesma NCM, descrição decide
  assert.equal(r.selo, 'ambar');
  assert.ok(r.matches.some((m) => m.id === 'art147'));
  assert.ok(temMatch(r, 'VIII', 7));
  assert.equal(consulta('96190000', { confirmadoItem: 'VIII-7' }).resultadoConfirmado.cClassTrib, '200035');
  assert.equal(consulta('96190000', { confirmadoItem: 'art147', saudeMenstrual: true }).resultadoConfirmado.cClassTrib, '200013');
});

test('casos-ouro 9-14: fórmula, dispositivo, cadeira, fertilizante, ração, medicamento', () => {
  let r = consulta('19011010', { confirmadoItem: 'I-4' }); // 9 fórmula infantil zero
  assert.equal(r.resultadoConfirmado.cClassTrib, '200003');
  r = consulta('21069090'); // fórmula erro inato: I-26 x VI mostrados (divergência registrada)
  assert.ok(temMatch(r, 'I', 26)); assert.ok(r.matches.some((m) => m.anexo === 'VI'));
  assert.ok(!r.resultadoConfirmado);
  r = consulta('90189099', { registroAnvisa: true, comprador: 'comum', confirmadoItem: 'IV-2' }); // 10
  assert.equal(r.resultadoConfirmado.cClassTrib, '200030'); assert.equal(r.resultadoConfirmado.reducaoIbsPercent, 60);
  r = consulta('90189099', { registroAnvisa: true, comprador: 'publico_cebas_sus', confirmadoItem: 'IV-2' });
  assert.equal(r.resultadoConfirmado.cClassTrib, '200005'); assert.equal(r.resultadoConfirmado.reducaoIbsPercent, 100);
  r = consulta('87131000', { confirmadoItem: 'XIII-2.1' }); // 11 cadeira de rodas zero
  assert.equal(r.resultadoConfirmado.cClassTrib, '200007');
  r = consulta('31052000', { destinacaoAgro: true, confirmadoItem: 'IX-2' }); // 12 fertilizante
  assert.equal(r.resultadoConfirmado.cClassTrib, '200038');
  assert.ok(r.matches.find((m) => m.id === 'IX-2').opcoes.some((o) => o.codigo === '515001'));
  r = consulta('31052000', { destinacaoAgro: false });
  assert.ok(!temMatch(r, 'IX', 2));
  r = consulta('23091000'); // 13 ração pet fora do IX
  assert.equal(r.selo, 'sem_match');
  r = consulta('30049099', { medicamento: true, registroAnvisa: true, confirmadoItem: 'art133' }); // 14 nunca zero automático
  assert.equal(r.resultadoConfirmado.cClassTrib, '200032'); assert.equal(r.resultadoConfirmado.reducaoIbsPercent, 60);
  assert.ok(r.naoDecidivel.some((n) => /art\. 146/.test(n.descricao)));
  assert.ok(!r.matches.some((m) => m.opcoes.some((o) => ['200009', '200010'].includes(o.codigo))));
});

test('casos-ouro 15-25: IS, monofásico, automóvel, RTS, XI, suco, sal, Anexo XIV', () => {
  let r = consulta('22021000'); // 15 refrigerante IS separado
  assert.ok(r.camadas.some((c) => c.tipo === 'imposto_seletivo'));
  r = consulta('22011000'); // água sem IS
  assert.ok(!r.camadas.some((c) => c.tipo === 'imposto_seletivo'));
  r = consulta('22030000'); // 16 cerveja IS, contribuinte não decidido
  assert.ok(r.camadas.some((c) => c.tipo === 'imposto_seletivo'));
  assert.ok(r.naoDecidivel.some((n) => /Seletivo/.test(n.descricao)));
  r = consulta('27101259'); // 17 gasolina monofásico
  assert.ok(r.camadas.some((c) => c.tipo === 'monofasico'));
  assert.match(r.motivo, /000001/);
  r = consulta('87032310'); // 18 automóvel PCD/taxista não decidível + IS
  assert.equal(r.selo, 'ambar');
  assert.ok(r.matches.some((m) => m.id === 'art149'));
  assert.ok(r.camadas.some((c) => c.tipo === 'imposto_seletivo'));
  r = consulta('99999999'); // 19 NCM inexistente
  assert.equal(r.selo, 'vermelho');
  r = consulta('61091000'); // 20 camiseta regra geral com ressalva
  assert.equal(r.selo, 'sem_match'); assert.match(r.motivo, /000001/);
  assert.match(r.motivo, /ressalvados regime específico/);
  r = consulta('10063021', { operacao: 'rts' }); // 21 RTS sem redução
  assert.equal(r.selo, 'vermelho'); assert.ok(!r.resultadoConfirmado);
  r = consulta('30049099', { operacao: 'rts', medicamentoUsoProprio: true });
  assert.ok(r.naoDecidivel.some((n) => /uso próprio|RTS/.test(n.descricao)));
  r = consulta('87091100', { comprador: 'comum' }); // 22 Anexo XI particular fora
  assert.ok(!r.matches.some((m) => m.anexo === 'XI'));
  r = consulta('87091100', { comprador: 'administracao_publica' });
  assert.ok(r.matches.some((m) => m.anexo === 'XI'));
  r = consulta('20091200'); // 23 suco: descrição (sem açúcar/conservantes) decide
  assert.ok(temMatch(r, 'VII', 10)); assert.equal(r.selo, 'ambar');
  r = consulta('25010090', { confirmadoItem: 'I-22' }); // 24 sal iodado zero
  assert.equal(r.resultadoConfirmado.cClassTrib, '200003');
  r = consulta('25010090');
  assert.ok(r.matches.some((m) => m.anexo === 'VI')); // cloreto industrial conforme descrição
  const base = ler('bases/ncm-lc214.v2026.12.22.json'); // 25 Anexo XIV não ressuscita
  assert.ok(!base.anexo_itens.some((i) => String(i.id).startsWith('XIV')));
  assert.ok(!base.vinculos.some((v) => ['200009', '200010'].includes(v.cclasstrib)));
});

test('integração mercadoria: redução só confirmada; injeção e zero de medicamento rejeitados', () => {
  const ok = bases.resolverMercadoria({ ncm: '10063021', confirmadoItem: 'I-1', confirmado: true, reducaoPercent: 100 });
  assert.equal(ok.reducaoIbsPercent, 100);
  assert.equal(ok.mercadoriaAplicada.cClassTrib, '200003');
  const semConfirmar = bases.resolverMercadoria({ ncm: '10063021', confirmadoItem: 'I-1' });
  assert.equal(semConfirmar.reducaoIbsPercent, 0);
  assert.match(semConfirmar.mercadoriaAplicada.motivoReducaoNaoAplicada, /não confirmado/);
  const injetado = bases.resolverMercadoria({ ncm: '61091000', confirmado: true, reducaoIbsPercent: 100, cClassTrib: '200003' });
  assert.ok(injetado.erro, 'cClassTrib injetado incompatível deve ser rejeitado');
  const zeroMed = bases.resolverMercadoria({ ncm: '30049099', medicamento: true, confirmadoItem: 'art133', cClassTrib: '200009', confirmado: true });
  assert.ok(zeroMed.erro);
  const incompleta = bases.resolverMercadoria({ ncm: '1006' });
  assert.ok(incompleta.erro);
  const diferimento = bases.resolverMercadoria({ ncm: '31052000', destinacaoAgro: true, confirmadoItem: 'IX-2', cClassTrib: '515001', confirmado: true });
  assert.ok(diferimento.erro, 'diferimento (515001) não vira desconto no cálculo');
});


test('quarentena: 2303.20.00/2303.30.00 fora do Anexo X, dentro do IX pelo prefixo 2303', () => {
  const base = ler('bases/ncm-lc214.v2026.12.22.json');
  assert.deepEqual(base.quarentena.map((q) => q.prefixo_ncm).sort(), ['23032000', '23033000']);
  for (const ncm of ['23032000', '23033000']) {
    const r = consulta(ncm);
    assert.ok(!r.matches.some((m) => m.id === 'X-11'));
    assert.ok(temMatch(r, 'IX', 7) && temMatch(r, 'IX', 20));
    assert.equal(r.selo, 'ambar'); // descrição/destinação decidem entre IX-7 e IX-20
  }
});

test('divergências lei x Calculadora declaradas item a item no manifesto', () => {
  const manifesto = ler('bases/manifesto-bases.json');
  const alertas = manifesto.alertas.join('\n');
  for (const trecho of ['1.10 e 2.10', 'item 34', 'itens 49 a 54', '1.4 a 1.12', 'XII e XIII']) {
    assert.ok(alertas.includes(trecho), `alerta ausente: ${trecho}`);
  }
  assert.ok(manifesto.bases.curadoria.sha256, 'curadoria com hash no manifesto');
  assert.equal(manifesto.bases.correlacao_lc116_nbs.arquivo, null);
});

test('exemplo do README e busca por descrição/código', () => {
  const r = bases.consultarNcm('10063021', { confirmadoItem: 'I-1' });
  assert.equal(r.resultadoConfirmado.cClassTrib, '200003');
  assert.ok(bases.consultarNcm('96190000').perguntas.length > 0);
  assert.ok(bases.buscarNcm('10063021').some((x) => x.ncmDigitos === '10063021'));
  assert.ok(bases.buscarNcm('fralda').length > 0);
  assert.deepEqual(bases.buscarNcm(''), []);
});
