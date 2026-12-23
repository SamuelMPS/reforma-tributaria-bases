// reforma-tributaria-bases — consulta às bases oficiais versionadas.
// Ferramenta educacional: não é parecer fiscal. Limites e licenças no
// README e no NOTICE. Sem rede, sem conta, sem dependência externa.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DATA_DIR = path.resolve(__dirname, '..', 'data');
const BASES_DIR = path.join(DATA_DIR, 'bases');

function loadJson(file) {
  return JSON.parse(fs.readFileSync(file, 'utf-8'));
}

export function normalizeText(text = '') {
  return String(text)
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
    .trim();
}

export function digitsOnly(text = '') {
  return String(text).replace(/\D/g, '');
}

// Bases versionadas geradas por scripts/gerar-bases-ncm.py (manifesto com
// hash) + curadoria separada. Nada aqui inventa código ou percentual:
// redução só vem da tabela cClassTrib IT 2025.002 v1.71.
export function loadBases() {
  const manifesto = loadJson(path.join(BASES_DIR, 'manifesto-bases.json'));
  const cclassBase = loadJson(path.join(BASES_DIR, manifesto.bases.cclasstrib.arquivo));
  const ncmBase = loadJson(path.join(BASES_DIR, manifesto.bases.ncm_lc214.arquivo));
  const curadoria = loadJson(path.join(BASES_DIR, 'curadoria-ncm.json'));

  const cclassPorCodigo = new Map(cclassBase.codigos.map((c) => [c.codigo, c]));
  const itemPorId = new Map(ncmBase.anexo_itens.map((i) => [i.id, i]));
  const descricoes = ncmBase.ncm_vigente.descricoes_8dig;
  const posicoes = ncmBase.ncm_vigente.descricoes_posicao;

  const versaoNcm = `Base NCM x LC 214 v${ncmBase.base.versao} (Calculadora RFB 1.7.3, MIT sem efeito vinculante; cClassTrib IT 2025.002 v1.71; NCM vigente ${ncmBase.ncm_vigente.ato || ''})`;
  const versaoCClass = 'cClassTrib IT 2025.002 v1.71 (30/10/2026)';

  function verificarManifesto() {
    const problemas = [];
    for (const chave of ['cclasstrib', 'ncm_lc214', 'curadoria']) {
      const b = manifesto.bases[chave];
      if (!b) continue; // manifesto antigo, sem curadoria registrada
      const arquivo = path.join(BASES_DIR, b.arquivo);
      const hash = crypto.createHash('sha256').update(fs.readFileSync(arquivo)).digest('hex');
      if (hash !== b.sha256) problemas.push(`${b.arquivo}: hash diverge do manifesto`);
    }
    return { ok: problemas.length === 0, problemas, divergencias: problemas };
  }

  function opcaoCClass(codigo, condicao) {
    const c = cclassPorCodigo.get(codigo);
    if (!c) return null;
    return {
      codigo: c.codigo,
      cst: c.cst,
      nome: c.nome_it || c.nome,
      reducaoIbsPercent: c.reducao_ibs_pct,
      reducaoCbsPercent: c.reducao_cbs_pct,
      fundamento: c.fundamento ? `LC 214/2025, art. ${c.fundamento.replace(/^Art\.?\s*/i, '')}` : null,
      vigente: c.vigente,
      condicao: condicao || null
    };
  }

  // Consulta NCM x LC 214. contexto (tudo opcional, nada presumido):
  // { descricaoConfirmada, confirmadoItem, comprador: 'comum'|'publico_cebas'|'administracao_publica',
  //   destinacaoAgro: true|false, registro: true|false, producaoNacional: true|false,
  //   medicamento: true|false, tipoMedicamento: 'soro_vacina', saudeMenstrual: true|false,
  //   operacao: 'interna'|'importacao'|'rts'|'zfm', medicamentoUsoProprio: true }
  function consultarNcm(ncmRaw, contextoBruto = {}) {
    // Aliases aceitos das rotas/UI; internamente um só vocabulário.
    const contexto = { ...contextoBruto };
    if (contexto.registro === undefined) contexto.registro = contexto.registroAnvisa;
    if (!contexto.descricaoConfirmada) contexto.descricaoConfirmada = contexto.confirmadoDescricao;
    if (contexto.comprador === 'publico_cebas_sus') contexto.comprador = 'publico_cebas';
    const ncm = digitsOnly(ncmRaw);
    const base = {
      ncm: ncm.length === 8 ? `${ncm.slice(0, 4)}.${ncm.slice(4, 6)}.${ncm.slice(6)}` : String(ncmRaw || ''),
      ncmDigitos: ncm,
      versaoBase: versaoNcm,
      naturezaBase: 'vínculo operacional da Calculadora RFB (MIT, sem efeito vinculante) conferido contra os anexos da LC 214; descrição e condição decidem',
      matches: [],
      excluidosPorExcecao: [],
      camadas: [],
      naoDecidivel: [],
      perguntas: [],
      resultadoConfirmado: null
    };
    if (ncm.length !== 8) {
      return { ...base, vigente: false, selo: 'vermelho', motivo: 'Informe a NCM completa de 8 dígitos. Capítulo ou posição sozinhos não decidem redução.' };
    }
    const descricaoOficial = descricoes[ncm] || null;
    if (!descricaoOficial) {
      return {
        ...base, vigente: false, selo: 'vermelho', descricaoOficial: null,
        motivo: `NCM ${base.ncm} não consta da tabela vigente (${ncmBase.ncm_vigente.ato || 'Siscomex'}). Pode estar extinta, desdobrada ou digitada errada — confira a classificação do produto antes de qualquer tratamento.`
      };
    }
    base.vigente = true;
    base.descricaoOficial = descricaoOficial;
    base.descricaoPosicao = posicoes[ncm.slice(0, 4)] || null;

    const operacao = contexto.operacao || 'interna';
    // Match prefixo + exceção (exceção vence inclusão).
    const porItem = new Map();
    for (const v of ncmBase.vinculos) {
      if (!ncm.startsWith(v.prefixo_ncm)) continue;
      const excecao = v.excecoes.find((e) => ncm.startsWith(e));
      const item = itemPorId.get(v.anexo_item_id);
      if (excecao) {
        base.excluidosPorExcecao.push({
          anexo: item.anexo, item: item.item, anexoItemId: item.id,
          prefixo: v.prefixo_ncm, excecao, cClassTrib: v.cclasstrib,
          motivo: `exceção ${excecao} retira este código do Anexo ${item.anexo}, item ${item.item}`
        });
        continue;
      }
      if (!porItem.has(item.id)) {
        porItem.set(item.id, {
          id: item.id, anexo: item.anexo, item: item.item, artigo: item.artigo,
          textoItem: item.texto_item, prefixos: new Set(), opcoes: new Map(),
          condicoes: curadoria.condicoes_por_anexo[item.anexo] || []
        });
      }
      const m = porItem.get(item.id);
      m.prefixos.add(v.prefixo_ncm);
      if (!m.opcoes.has(v.cclasstrib)) m.opcoes.set(v.cclasstrib, opcaoCClass(v.cclasstrib));
    }
    let matches = [...porItem.values()].map((m) => ({
      id: m.id, anexo: m.anexo, item: m.item, artigo: m.artigo, textoItem: m.textoItem,
      prefixo: [...m.prefixos].sort((a, b) => b.length - a.length)[0],
      condicoes: m.condicoes,
      opcoes: [...m.opcoes.values()].filter(Boolean)
    }));
    // Ressalva entre anexos: VII ressalva I e XV (zero vence 60%).
    const temZeroIouXV = matches.some((m) => m.anexo === 'I' || m.anexo === 'XV');
    if (temZeroIouXV) {
      const removidos = matches.filter((m) => m.anexo === 'VII');
      for (const r of removidos) {
        base.excluidosPorExcecao.push({
          anexo: 'VII', item: r.item, anexoItemId: r.id, prefixo: r.prefixo, excecao: null,
          motivo: 'Anexo VII ressalva os produtos dos Anexos I e XV; havendo match nesses anexos, o VII não se soma'
        });
      }
      matches = matches.filter((m) => m.anexo !== 'VII');
    }
    // Condições declaradas que retiram match (nunca presumidas).
    const retirar = (pred, motivo) => {
      for (const m of matches.filter(pred)) {
        base.excluidosPorExcecao.push({ anexo: m.anexo, item: m.item, anexoItemId: m.id, prefixo: m.prefixo, excecao: null, motivo });
      }
      matches = matches.filter((m) => !pred(m));
    };
    if (contexto.destinacaoAgro === false) {
      retirar((m) => m.anexo === 'IX', 'destinação declarada fora do uso agropecuário/aquícola (ou animal doméstico): Anexo IX fora (art. 138)');
    }
    if (contexto.registro === false) {
      retirar((m) => ['IV', 'XII'].includes(m.anexo), 'sem registro/regularização na Anvisa declarado: sem redução dos Anexos IV/XII');
    }
    if (contexto.producaoNacional === false) {
      retirar((m) => m.anexo === 'X', 'produção nacional não declarada como nacional: Anexo X fora (art. 139)');
    }
    if (contexto.comprador === 'comum') {
      retirar((m) => m.anexo === 'XI', 'fornecimento a particular declarado: Anexo XI é para a administração pública (art. 142, I); regra geral');
    }
    // Regras sem anexo (descrição/condição decidem).
    const regras = [];
    for (const regra of curadoria.regras_sem_anexo) {
      const prefixos = regra.prefixos_ncm || regra.prefixos_alerta || [];
      if (!prefixos.some((p) => ncm.startsWith(p))) continue;
      if (regra.id === 'art147') {
        if (contexto.saudeMenstrual === false) continue;
        regras.push({
          id: regra.id, anexo: null, item: null, artigo: regra.artigo, textoItem: regra.descricao,
          prefixo: '96190000', condicoes: ['requisitos da Anvisa (art. 147, parágrafo único)'],
          opcoes: [opcaoCClass(regra.cclasstrib, 'só se for absorvente/tampão/calcinha absorvente/coletor menstrual')],
          pergunta: regra.pergunta
        });
      } else if (regra.id === 'art133') {
        if (contexto.medicamento === false) continue;
        regras.push({
          id: regra.id, anexo: null, item: null, artigo: regra.artigo, textoItem: regra.descricao,
          prefixo: ncm.slice(0, 4), condicoes: ['registro na Anvisa ou farmácia de manipulação', 'zero do art. 146 depende da lista de 120 dias, não localizada — não confirmado'],
          opcoes: [opcaoCClass(regra.cclasstrib, 'só se medicamento registrado/manipulação; zero nunca automático nesta base')],
          pergunta: regra.pergunta
        });
        base.naoDecidivel.push({
          id: 'medicamento-zero',
          descricao: 'Alíquota zero de medicamento (art. 146) não é decidível por NCM: depende de linha de cuidado, registro sanitário e da lista do ato conjunto MF/CGIBS (120 dias), não localizada em fonte primária em 22/12/2026. Regra geral declarada: 60% (art. 133).',
          fundamento: 'LC 214/2025, arts. 133 e 146'
        });
      } else if (regra.id === 'art146-soros-vacinas') {
        if (contexto.tipoMedicamento !== 'soro_vacina') continue;
        regras.push({
          id: regra.id, anexo: null, item: null, artigo: regra.artigo, textoItem: regra.descricao,
          prefixo: '3002', condicoes: ['soro ou vacina registrado na Anvisa, declarado'],
          opcoes: [opcaoCClass(regra.cclasstrib, 'só soro/vacina registrado declarado')],
          pergunta: regra.pergunta
        });
      } else if (regra.id === 'art149') {
        regras.push({
          id: regra.id, anexo: null, item: null, artigo: regra.artigo, textoItem: regra.descricao,
          prefixo: '8703', condicoes: ['adquirente PCD/TEA ou taxista', 'fabricação nacional, teto de preço e benefício limitado'],
          opcoes: [opcaoCClass(regra.cclasstrib, 'só nas condições do art. 149, declaradas')],
          pergunta: regra.pergunta
        });
        base.naoDecidivel.push({
          id: 'automovel-pcd-taxista',
          descricao: 'Zero de automóvel (arts. 149-156) depende do adquirente, da fabricação nacional e dos tetos — não decidível por NCM.',
          fundamento: 'LC 214/2025, arts. 149 a 156'
        });
      }
    }
    matches = [...matches, ...regras];
    // Camadas separadas: IS e monofásico (alerta, sem alíquota/redução).
    const isPrefixo = ncmBase.imposto_seletivo_prefixos.find((p) => ncm.startsWith(p));
    if (isPrefixo) {
      const nd = curadoria.nao_decidivel.find((x) => x.id === 'imposto-seletivo');
      base.camadas.push({ tipo: 'imposto_seletivo', prefixo: isPrefixo, descricao: nd.descricao, fundamento: nd.fundamento });
      base.naoDecidivel.push({ id: nd.id, descricao: nd.descricao, fundamento: nd.fundamento });
    }
    const mono = curadoria.nao_decidivel.find((x) => x.id === 'monofasico');
    if (mono.prefixos_alerta.some((p) => ncm.startsWith(p))) {
      base.camadas.push({ tipo: 'monofasico', prefixo: mono.prefixos_alerta.find((p) => ncm.startsWith(p)), descricao: mono.descricao, fundamento: mono.fundamento });
      base.naoDecidivel.push({ id: mono.id, descricao: mono.descricao, fundamento: mono.fundamento });
    }
    if (operacao === 'zfm') {
      const nd = curadoria.nao_decidivel.find((x) => x.id === 'zfm');
      base.naoDecidivel.push({ id: nd.id, descricao: nd.descricao, fundamento: nd.fundamento });
    }
    if (operacao === 'importacao') {
      const nd = curadoria.nao_decidivel.find((x) => x.id === 'importacao');
      base.naoDecidivel.push({ id: nd.id, descricao: nd.descricao, fundamento: nd.fundamento });
    }
    // Exclusão de vínculo genérico não aparece se o mesmo item casou por
    // prefixo explícito mais específico (ex.: cogumelo VII-14 via 07095).
    const idsMatch = new Set(matches.map((m) => m.id));
    base.excluidosPorExcecao = base.excluidosPorExcecao.filter((e) => !idsMatch.has(e.anexoItemId));
    base.matches = matches.sort((a, b) => b.prefixo.length - a.prefixo.length || String(a.id).localeCompare(String(b.id)));

    if (operacao === 'rts' && !(contexto.medicamentoUsoProprio === true && contexto.medicamento === true)) {
      const nd = curadoria.nao_decidivel.find((x) => x.id === 'rts');
      return {
        ...base, selo: 'vermelho',
        motivo: 'Remessa RTS: redução/zero de anexo não se aplica (art. 126, § 6º), salvo medicamento acabado para uso próprio declarado. Matches abaixo são só referência do produto, não da operação.',
        naoDecidivel: [...base.naoDecidivel, { id: nd.id, descricao: nd.descricao, fundamento: nd.fundamento }]
      };
    }
    if (operacao === 'zfm') {
      return { ...base, selo: 'vermelho', motivo: 'Operação com ZFM/ALC não é decidível por NCM nesta base (origem, destino e habilitação decidem). Matches são referência, sem resultado fechado.' };
    }
    if (matches.length === 0) {
      return {
        ...base, selo: 'sem_match',
        motivo: 'Nenhum anexo casou nesta versão da base: regra geral (CST 000, cClassTrib 000001), sem redução — ressalvados regime específico, Imposto Seletivo e monofásico não avaliados pelo código.',
        regraGeral: opcaoCClass('000001')
      };
    }
    // Perguntas que resolvem o âmbar.
    const perguntas = [];
    const tratamentos = new Set(matches.flatMap((m) => m.opcoes.map((o) => `${o.codigo}:${o.reducaoIbsPercent}`)));
    const escolhidoPrevio = contexto.confirmadoItem
      ? matches.find((m) => m.id === contexto.confirmadoItem)
      : null;
    const relevantes = escolhidoPrevio ? [escolhidoPrevio] : matches;
    if (matches.length > 1 && !escolhidoPrevio) {
      perguntas.push('Qual descrição é a do seu produto? Os matches abaixo têm tratamentos diferentes e a descrição decide — esta base não escolhe por você.');
    }
    for (const m of relevantes) if (m.pergunta && !escolhidoPrevio) perguntas.push(m.pergunta);
    const precisaComprador = relevantes.some((m) => ['IV', 'V', 'VI'].includes(m.anexo));
    if (precisaComprador && !contexto.comprador) perguntas.push(curadoria.perguntas.comprador);
    if (relevantes.some((m) => m.anexo === 'XI') && !contexto.comprador) perguntas.push(curadoria.perguntas.comprador_xi);
    if (relevantes.some((m) => m.anexo === 'IX') && contexto.destinacaoAgro === undefined) perguntas.push(curadoria.perguntas.destinacao_agro);
    if (relevantes.some((m) => ['IV', 'XII'].includes(m.anexo)) && contexto.registro === undefined) perguntas.push(curadoria.perguntas.registro);
    if (!contexto.descricaoConfirmada && !contexto.confirmadoItem) perguntas.push(curadoria.perguntas.descricao);
    base.perguntas = [...new Set(perguntas)];

    // Resultado confirmado: descrição escolhida + condição de comprador resolvida.
    const escolhido = contexto.confirmadoItem
      ? matches.find((m) => m.id === contexto.confirmadoItem)
      : (contexto.descricaoConfirmada && matches.length === 1 ? matches[0] : null);
    if (escolhido) {
      let opcao = null;
      let pendencia = null;
      if (['IV', 'V', 'VI'].includes(escolhido.anexo)) {
        const mapa = curadoria.opcoes_comprador[escolhido.anexo];
        if (contexto.comprador === 'publico_cebas') opcao = escolhido.opcoes.find((o) => o.codigo === mapa.publico_cebas);
        else if (contexto.comprador === 'comum' || contexto.comprador === 'administracao_publica') opcao = escolhido.opcoes.find((o) => o.codigo === mapa.comum);
        else pendencia = curadoria.perguntas.comprador;
      } else if (escolhido.anexo === 'IX') {
        // 200038 (redução) é o resultado; 515001 (diferimento) é eixo
        // separado e não vira desconto no cálculo.
        opcao = escolhido.opcoes.find((o) => o.codigo === '200038') || escolhido.opcoes[0];
        if (contexto.destinacaoAgro === undefined) pendencia = curadoria.perguntas.destinacao_agro;
      } else if (escolhido.anexo === 'XI') {
        if (contexto.comprador === 'administracao_publica' || contexto.comprador === 'publico_cebas') {
          opcao = escolhido.opcoes.find((o) => o.codigo === '200043');
        } else if (contexto.segurancaInformacaoSocioBr === true) {
          opcao = escolhido.opcoes.find((o) => o.codigo === '200044');
        } else pendencia = curadoria.perguntas.comprador_xi;
      } else {
        opcao = escolhido.opcoes[0];
      }
      if (opcao && !pendencia) {
        base.resultadoConfirmado = {
          anexoItemId: escolhido.id, anexo: escolhido.anexo, item: escolhido.item,
          artigo: escolhido.artigo, textoItem: escolhido.textoItem,
          cClassTrib: opcao.codigo, cst: opcao.cst, nomeCClassTrib: opcao.nome,
          reducaoIbsPercent: opcao.reducaoIbsPercent, reducaoCbsPercent: opcao.reducaoCbsPercent,
          fundamento: opcao.fundamento, versaoBase: versaoNcm
        };
      } else if (pendencia) {
        base.perguntas = [...new Set([pendencia, ...base.perguntas])];
      }
    }
    const selo = base.resultadoConfirmado && tratamentos.size >= 1 && base.perguntas.length === 0
      ? 'verde'
      : 'ambar';
    return {
      ...base, selo,
      motivo: selo === 'verde'
        ? 'Enquadrado pela lista, com descrição e condições confirmadas por você.'
        : 'Depende de confirmação: responda à pergunta que resolve o enquadramento. Sem resposta, nenhum número único é fechado.'
    };
  }

  // Integração com o cálculo de mercadoria (ponto único, espelha
  // resolverServico): redução só com enquadramento confirmado pelo
  // usuário e resolvido no servidor; percentual nunca vem do cliente.
  function resolverMercadoria(mercadoria) {
    if (mercadoria === undefined || mercadoria === null) return null;
    if (typeof mercadoria !== 'object' || Array.isArray(mercadoria)) {
      return { erro: 'mercadoria inválida: informe ncm de 8 dígitos e o enquadramento confirmado.' };
    }
    const ncm = digitsOnly(mercadoria.ncm || '');
    if (ncm.length !== 8) {
      return { erro: 'mercadoria incompleta: informe a NCM exata de 8 dígitos. Sem NCM exata, o cálculo usa a regra geral com premissa declarada.' };
    }
    if (['200009', '200010'].includes(String(mercadoria.cClassTrib || ''))) {
      return { erro: 'Medicamento com alíquota zero (200009/200010) não é confirmável nesta base: depende da lista do ato conjunto MF/CGIBS (art. 146, § 3º), não localizada. Regra geral declarada: 60% (art. 133, cClassTrib 200032), se medicamento registrado.' };
    }
    const contexto = {
      descricaoConfirmada: mercadoria.confirmado === true,
      confirmadoItem: mercadoria.anexoItemId || mercadoria.confirmadoItem || null,
      comprador: mercadoria.comprador || null,
      destinacaoAgro: mercadoria.destinacaoAgro,
      registro: mercadoria.registro ?? mercadoria.registroAnvisa,
      producaoNacional: mercadoria.producaoNacional,
      medicamento: mercadoria.medicamento,
      tipoMedicamento: mercadoria.tipoMedicamento || null,
      saudeMenstrual: mercadoria.saudeMenstrual,
      operacao: mercadoria.operacao || 'interna',
      medicamentoUsoProprio: mercadoria.medicamentoUsoProprio === true,
      segurancaInformacaoSocioBr: mercadoria.segurancaInformacaoSocioBr === true
    };
    const consulta = consultarNcm(ncm, contexto);
    if (!consulta.vigente) return { erro: consulta.motivo };
    const confirmado = mercadoria.confirmado === true;
    let resultado = consulta.resultadoConfirmado;
    if (mercadoria.cClassTrib) {
      const codigosPossiveis = consulta.matches.flatMap((m) => m.opcoes.map((o) => o.codigo));
      if (!codigosPossiveis.includes(String(mercadoria.cClassTrib))) {
        return { erro: `cClassTrib ${mercadoria.cClassTrib} incompatível com a NCM ${consulta.ncm} nesta base. Opções: ${[...new Set(codigosPossiveis)].join(', ') || 'nenhuma (regra geral 000001)'}.` };
      }
      if (resultado && resultado.cClassTrib !== String(mercadoria.cClassTrib)) {
        return { erro: `cClassTrib ${mercadoria.cClassTrib} não é o resultado do enquadramento confirmado (${resultado.cClassTrib}). Confira comprador/descrição.` };
      }
    }
    const temReducao = resultado && (resultado.reducaoIbsPercent > 0 || resultado.reducaoCbsPercent > 0);
    let reducaoAplicada = false;
    let motivo = null;
    if (consulta.selo === 'vermelho') {
      motivo = consulta.motivo;
      resultado = null;
    } else if (!resultado) {
      motivo = consulta.selo === 'sem_match'
        ? 'nenhum anexo casou nesta versão da base: regra geral, sem redução.'
        : `enquadramento não fechado (${consulta.perguntas[0] || 'confirme a descrição e as condições'}): cálculo integral, sem redução.`;
    } else if (!temReducao) {
      motivo = `cClassTrib ${resultado.cClassTrib} sem redução de alíquota (CST ${resultado.cst}).`;
    } else if (!confirmado) {
      motivo = 'condição não confirmada: enquadramento não confirmado pelo usuário; cálculo integral, sem a redução do produto.';
    } else {
      reducaoAplicada = true;
    }
    const mercadoriaAplicada = {
      ncm: consulta.ncm,
      descricaoOficial: consulta.descricaoOficial,
      selo: consulta.selo,
      anexoItemId: resultado?.anexoItemId || null,
      anexo: resultado?.anexo || null,
      item: resultado?.item || null,
      artigo: resultado?.artigo || null,
      textoItem: resultado?.textoItem || null,
      cst: resultado?.cst || '000',
      cClassTrib: resultado?.cClassTrib || '000001',
      nomeCClassTrib: resultado?.nomeCClassTrib || cclassPorCodigo.get('000001')?.nome,
      reducaoIbsPercent: resultado?.reducaoIbsPercent || 0,
      reducaoCbsPercent: resultado?.reducaoCbsPercent || 0,
      reducaoAplicada,
      motivoReducaoNaoAplicada: motivo,
      confirmado,
      fundamento: resultado?.fundamento || null,
      camadas: consulta.camadas,
      naoDecidivel: consulta.naoDecidivel,
      perguntas: consulta.perguntas,
      versaoBase: versaoNcm,
      naturezaBase: consulta.naturezaBase
    };
    return {
      mercadoriaAplicada,
      reducaoIbsPercent: reducaoAplicada ? mercadoriaAplicada.reducaoIbsPercent : 0,
      reducaoCbsPercent: reducaoAplicada ? mercadoriaAplicada.reducaoCbsPercent : 0,
      mercadoriaMeta: mercadoriaAplicada,
      consulta
    };
  }

  function buscarNcm(query = '', limit = 12) {
    const q = normalizeText(query);
    const qDigits = digitsOnly(query);
    const lim = Math.max(1, Math.min(30, Number(limit) || 12));
    if (!q) return [];
    const scored = [];
    for (const [codigo, descricao] of Object.entries(descricoes)) {
      let score = null;
      if (qDigits.length >= 2 && codigo.startsWith(qDigits)) score = 0;
      else if (q.length >= 3 && normalizeText(descricao).includes(q)) score = 1;
      else if (q.length >= 3 && q.split(/\s+/).every((t) => normalizeText(descricao).includes(t))) score = 2;
      if (score !== null) scored.push({ codigo, descricao, score });
      if (scored.length > 400 && score === null) continue;
    }
    return scored
      .sort((a, b) => a.score - b.score || a.codigo.localeCompare(b.codigo))
      .slice(0, lim)
      .map(({ codigo, descricao }) => ({
        ncm: `${codigo.slice(0, 4)}.${codigo.slice(4, 6)}.${codigo.slice(6)}`,
        ncmDigitos: codigo,
        descricao,
        descricaoPosicao: posicoes[codigo.slice(0, 4)] || null
      }));
  }

  return {
    manifesto,
    cclassBase,
    ncmBase,
    curadoria,
    cclassPorCodigo,
    versaoNcm,
    versaoCClass,
    verificarManifesto,
    consultarNcm,
    resolverMercadoria,
    buscarNcm,
    opcaoCClass,
    summary() {
      return {
        cclasstrib: {
          versao: manifesto.bases.cclasstrib.versao,
          codigos: manifesto.bases.cclasstrib.contagens.codigos,
          vigentes: manifesto.bases.cclasstrib.contagens.vigentes,
          sha256: manifesto.bases.cclasstrib.sha256
        },
        ncmLc214: {
          versao: manifesto.bases.ncm_lc214.versao,
          vinculos: manifesto.bases.ncm_lc214.contagens.vinculos,
          prefixos: manifesto.bases.ncm_lc214.contagens.prefixos_distintos,
          excecoes: manifesto.bases.ncm_lc214.contagens.excecoes,
          ncmVigentes: manifesto.bases.ncm_lc214.contagens.ncm_8dig_vigentes,
          quarentena: manifesto.bases.ncm_lc214.contagens.quarentena,
          sha256: manifesto.bases.ncm_lc214.sha256,
          natureza: 'Calculadora RFB MIT, sem efeito vinculante; descrição/condição decidem'
        },
        manifestoOk: verificarManifesto().ok
      };
    }
  };
}
