#!/usr/bin/env node
// Verificação local das bases oficiais versionadas: manifesto/hash,
// estrutura, quarentena, divergências declaradas e casos-ouro mínimos.
// Sem rede, sem conta, sem dependência: `node scripts/verificar-bases.mjs`
// Exit != 0 significa base reprovada — não use nem publique assim.
// Ferramenta educacional; não é parecer fiscal (README/NOTICE).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadBases } from '../src/bases.mjs';

const DATA = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'data');
const ler = (f) => JSON.parse(fs.readFileSync(path.join(DATA, f), 'utf-8'));
const falhas = [];
const confere = (cond, msg) => { if (!cond) falhas.push(msg); };

const bases = loadBases();
const manifesto = bases.verificarManifesto();
confere(manifesto.ok, `manifesto divergente: ${JSON.stringify(manifesto.divergencias)}`);

// cClassTrib IT 2025.002 v1.71: contagens e códigos que não existem.
const oficial = ler('bases/cclasstrib-it-2025.002-v1.71.json');
const vigentes = new Map(oficial.codigos.filter((c) => c.vigente).map((c) => [c.codigo, c]));
confere(oficial.codigos.length === 173, `cClassTrib total ${oficial.codigos.length} != 173`);
confere(vigentes.size === 170, `cClassTrib vigentes ${vigentes.size} != 170`);
confere(oficial.csts.length === 18, `CST ${oficial.csts.length} != 18`);
for (const proibido of ['210001', '210002', '210003', '222002']) {
  confere(!vigentes.has(proibido), `${proibido} passou a existir: revisão fiscal humana obrigatória`);
}

// NCM x LC 214: Anexo XIV revogado fora, medicamento-zero nunca
// automático, quarentena declarada com os 2 vínculos conhecidos.
const baseNcm = ler('bases/ncm-lc214.v2026.12.22.json');
confere(!baseNcm.anexo_itens.some((i) => String(i.id).startsWith('XIV')), 'Anexo XIV revogado ressuscitou');
confere(!baseNcm.vinculos.some((v) => ['200009', '200010'].includes(v.cclasstrib)),
  'medicamento zero vinculado por NCM (nunca automático)');
confere(baseNcm.quarentena.length === 2,
  `quarentena com ${baseNcm.quarentena.length} vínculos, esperado 2 declarados no manifesto`);
confere(baseNcm.vinculos.length === 906, `vínculos ${baseNcm.vinculos.length} != 906`);
const manifestoJson = ler('bases/manifesto-bases.json');
// Contagens do manifesto contra os dados, não só contra o próprio manifesto.
const cont = manifestoJson.bases.ncm_lc214.contagens;
confere(baseNcm.anexo_itens.length === cont.anexo_itens, 'anexo_itens diverge do manifesto');
confere(new Set(baseNcm.vinculos.map((v) => v.prefixo_ncm)).size === cont.prefixos_distintos,
  'prefixos distintos divergem do manifesto');
confere(baseNcm.vinculos.reduce((s, v) => s + v.excecoes.length, 0) === cont.excecoes,
  'exceções divergem do manifesto');
confere(Object.keys(baseNcm.ncm_vigente.descricoes_8dig).length === cont.ncm_8dig_vigentes,
  'NCM vigentes divergem do manifesto');
confere(baseNcm.imposto_seletivo_prefixos.length === cont.is_prefixos, 'prefixos IS divergem do manifesto');
confere(JSON.stringify(baseNcm.quarentena) === JSON.stringify(manifestoJson.quarentena),
  'quarentena da base difere da quarentena do manifesto');
confere(Boolean(manifestoJson.bases.curadoria?.sha256), 'curadoria sem hash no manifesto');
// Vínculo só para cClassTrib vigente e sem duplicidade.
const chaves = new Set(baseNcm.vinculos.map((v) => `${v.prefixo_ncm}|${v.anexo_item_id}|${v.cclasstrib}`));
confere(chaves.size === baseNcm.vinculos.length, 'vínculo duplicado');
confere(baseNcm.vinculos.every((v) => vigentes.has(v.cclasstrib)),
  'vínculo para cClassTrib inexistente ou não vigente');
// Divergências lei x Calculadora declaradas item a item.
const alertas = (manifestoJson.alertas || []).join('\n');
for (const trecho of ['1.10 e 2.10', 'item 34', 'itens 49 a 54', '1.4 a 1.12', 'XII e XIII']) {
  confere(alertas.includes(trecho), `divergência não declarada no manifesto: ${trecho}`);
}
// Quarentena não pode virar resposta: as duas NCM casam no Anexo IX
// pelo prefixo 2303, nunca no item 11 do Anexo X.
for (const ncm of ['23032000', '23033000']) {
  const r = bases.consultarNcm(ncm);
  confere(!r.matches.some((m) => m.id === 'X-11'), `${ncm} casou no Anexo X item 11 (quarentena)`);
  confere(r.matches.some((m) => m.id === 'IX-7') && r.matches.some((m) => m.id === 'IX-20'),
    `${ncm} perdeu a cobertura do prefixo 2303 nos itens IX-7/IX-20`);
}
confere(manifestoJson.bases.correlacao_lc116_nbs.arquivo === null,
  'correlação LC 116 x NBS (Anexo VIII, CC BY-ND) não pode ser distribuída neste repositório');
if (fs.existsSync(path.join(DATA, 'correlacao_lc116_nbs.json'))) {
  console.log('Aviso: data/correlacao_lc116_nbs.json existe localmente (gerado por você). ' +
    'É derivado do Anexo VIII (CC BY-ND 3.0): não redistribua nem versione — o .gitignore já o exclui.');
}

// Casos-ouro mínimos (suíte completa 1-25 em test/bases.test.mjs).
const ouro = [
  ['10063021', { confirmadoItem: 'I-1' }, '200003'],
  ['96190000', { confirmadoItem: 'VIII-7' }, '200035'],
  ['96190000', { confirmadoItem: 'art147', saudeMenstrual: true }, '200013'],
  ['30049099', { medicamento: true, registroAnvisa: true, confirmadoItem: 'art133' }, '200032'],
  ['90189099', { registroAnvisa: true, comprador: 'comum', confirmadoItem: 'IV-2' }, '200030'],
  ['90189099', { registroAnvisa: true, comprador: 'publico_cebas_sus', confirmadoItem: 'IV-2' }, '200005']
];
for (const [ncm, ctx, esperado] of ouro) {
  const r = bases.consultarNcm(ncm, ctx);
  confere(r.resultadoConfirmado?.cClassTrib === esperado,
    `caso-ouro ${ncm}: esperado ${esperado}, veio ${r.resultadoConfirmado?.cClassTrib || r.selo}`);
}
confere(bases.consultarNcm('99999999').selo === 'vermelho', 'NCM inexistente deve ser vermelho');
confere(bases.consultarNcm('10063021', { operacao: 'rts' }).selo === 'vermelho', 'RTS deve ser vermelho');
confere(bases.consultarNcm('10063021', { operacao: 'zfm' }).selo === 'vermelho', 'ZFM deve ser vermelho');

if (falhas.length) {
  console.error(`Bases REPROVADAS (${falhas.length}):`);
  for (const f of falhas) console.error(`- ${f}`);
  process.exit(1);
}
const s = bases.summary();
console.log(`Bases OK: cClassTrib ${s.cclasstrib.vigentes} vigentes (${s.cclasstrib.versao}); ` +
  `NCM x LC 214 v${s.ncmLc214.versao}: ${s.ncmLc214.vinculos} vínculos, ${s.ncmLc214.prefixos} prefixos, ` +
  `${s.ncmLc214.excecoes} exceções, ${s.ncmLc214.ncmVigentes} NCM vigentes, quarentena ${s.ncmLc214.quarentena}.`);
console.log('Bases preliminares e não vinculantes. Não é parecer fiscal: confira a legislação vigente e o seu contador.');
