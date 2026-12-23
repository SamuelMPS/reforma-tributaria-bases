#!/usr/bin/env python3
"""Gera localmente a base enxuta LC 116 x NBS (serviço exato).

ATENÇÃO — Anexo VIII sob CC BY-ND 3.0: o JSON gerado é material derivado
da fonte oficial e NÃO é distribuído neste repositório nem deve ser
redistribuído. Este gerador existe para você gerar a base na sua máquina,
a partir da fonte oficial, para uso próprio. Atribuição completa no NOTICE.

Saída (local, fora do versionamento): data/correlacao_lc116_nbs.json (manifesto resumido,
pares item x NBS com cTribNac, atividades SN, cIndOp e cClassTrib com
redução IBS/CBS, fundamento e aceito_nfse, itens sem par na fonte e a
regra de substituição de cIndOp da aba própria da planilha). Nenhum binário oficial fica
no repositório: os .xlsx/.json de fonte são baixados dos portais oficiais
e passados por caminho na linha de comando.

Fonte principal: Anexo VIII - Tabela de Correlação (Portal da NFS-e, RTC),
v1.02.00 de 26/10/2026 (.xlsx oficial, material preliminar/não vinculante).

A planilha é feita para leitura humana: 2.309 mesclagens definem o escopo de
cada valor (item, COD_ATIV_SN, INDOP e cClassTrib valem por bloco; linhas de
continuação só com cClassTrib ou só com INDOP são alternativas do par
item x NBS corrente, porque a célula da NBS está mesclada sobre elas).
Este parser expande as mesclagens (equivalente a forward-fill por bloco,
mas guiado pelo intervalo mesclado, não por heurística) e agrupa por par,
coletando os conjuntos de INDOP x local e de cClassTrib alternativos.
Célula vazia fora de mesclagem é lacuna real da fonte e vira null + alerta
de qualidade no manifesto; nunca é preenchida por inferência.

Joins (ambos opcionais; sem eles os campos ficam null, nunca estimados):
  --cclasstrib  snapshot JSON da tabela cClassTrib (IT 2025.002) extraído da
                consulta oficial do Portal DF-e SVRS, ou --svrs-html com o
                HTML dessa consulta (extrai e salva o snapshot).
  --anexo-b     .xlsx oficial do Anexo B (cTribNac) do Portal da NFS-e.

Uso (a partir da raiz deste repositório, com as fontes oficiais baixadas fora dele):
  python3 scripts/gerar-base-servicos.py \
    --anexo-viii /caminho/anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx \
    --cclasstrib /caminho/cclasstrib-svrs-2026-12-22.json \
    --anexo-b /caminho/anexo-b-nbs2-lista-servico-nacional-snnfse-v1.01-20260122.xlsx \
    --saida data/correlacao_lc116_nbs.json

--anexo-viii é o caminho do .xlsx oficial do Anexo VIII (obrigatório).
Sem --cclasstrib/--anexo-b, redução/fundamento/cTribNac saem null —
percentual nunca é estimado. Para atualizar o snapshot cClassTrib, baixe
o HTML da consulta SVRS e rode com --svrs-html <arquivo>.

Dependência: openpyxl (pip install openpyxl). Resto é biblioteca padrão.
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path


HASH_ANEXO_VIII_V102 = "12cc80bc92687856b47e961b98cdbaa3f8cae568c099b3ef71994e73482ac7d0"


def _openpyxl():
    try:
        import openpyxl
    except ImportError:
        sys.exit("ERRO: falta o openpyxl para ler o .xlsx oficial. "
                 "Instale com: pip install openpyxl")
    return openpyxl


CABECALHO_ESPERADO = [
    "Item LC 116", "Descrição Item", "NBS", "DESCRIÇÃO NBS", "COD_ATIV_SN",
    "DESCRIÇÃO ATIV_SN", "INDOP", "Local incidência IBS", "cClassTrib",
    "nome cClassTrib",
]
# Contagens conhecidas da v1.02.00 (conferidas na geração de referência). Divergência
# não aborta (versão nova pode mudar), mas gera alerta no manifesto.
ESPERADO_V102 = {"pares": 997, "itens": 209, "nbs": 731,
                 "cclasstrib": 32, "cindop": 24}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def codigo6(valor):
    """Código de 6 dígitos como string com zeros à esquerda (nunca int)."""
    if valor is None:
        return None
    s = str(valor).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s.zfill(6)


def texto(valor):
    if valor is None:
        return None
    s = str(valor).strip()
    return s or None


def expandir_mesclagens(ws, max_col=10):
    """Retorna dict (linha, coluna) -> valor herdado da mesclagem."""
    herdado = {}
    for rng in ws.merged_cells.ranges:
        if rng.min_col > max_col:
            continue  # colunas K/L vazias e mesclagens de rodapé
        valor = ws.cell(rng.min_row, rng.min_col).value
        for r in range(rng.min_row, rng.max_row + 1):
            for c in range(rng.min_col, min(rng.max_col, max_col) + 1):
                herdado[(r, c)] = valor
    return herdado


def ler_anexo_viii(path):
    wb = _openpyxl().load_workbook(path, data_only=True)
    if "tabela geral" not in wb.sheetnames:
        sys.exit(f"ERRO: aba 'tabela geral' ausente em {path}: {wb.sheetnames}")
    ws = wb["tabela geral"]
    cabecalho = [texto(ws.cell(1, c).value) for c in range(1, 11)]
    if cabecalho != CABECALHO_ESPERADO:
        sys.exit(f"ERRO: cabeçalho divergente do esperado.\n"
                 f"  esperado: {CABECALHO_ESPERADO}\n  lido:     {cabecalho}")
    herdado = expandir_mesclagens(ws)

    def celula(r, c):
        v = ws.cell(r, c).value
        return v if v is not None else herdado.get((r, c))

    pares = OrderedDict()
    itens_sem_par = []
    lacunas = []
    linhas_fisicas = linhas_uteis = linhas_branco = 0
    ultima_linha_dado = 1
    for r in range(2, ws.max_row + 1):
        vals = [celula(r, c) for c in range(1, 11)]
        if all(v is None for v in vals):
            continue
        ultima_linha_dado = r
    for r in range(2, ultima_linha_dado + 1):
        linhas_fisicas += 1
        # Linha fisicamente em branco (mesmo dentro de mesclagem) não traz
        # informação nova: conta como branco e não entra em linhas_origem.
        if all(ws.cell(r, c).value is None for c in range(1, 11)):
            linhas_branco += 1
            continue
        item, desc_item, nbs, desc_nbs, cod_sn, desc_sn, indop, local, \
            cclass, nome_cclass = [celula(r, c) for c in range(1, 11)]
        linhas_uteis += 1
        item = texto(item)
        nbs = texto(nbs)
        if item and not nbs:  # ex.: 99.01.01, sem NBS na fonte
            itens_sem_par.append({
                "item_lc116": item,
                "descricao_item_oficial": texto(desc_item),
                "descricao_nbs_oficial": texto(desc_nbs),
                "nota": "Item sem NBS no Anexo VIII; nenhum par gerado "
                        "(NBS não inventada).",
                "linhas_origem": [r],
            })
            continue
        if not item or not nbs:
            lacunas.append({"linha": r, "tipo": "linha sem item ou sem NBS",
                            "item": item, "nbs": nbs})
            continue
        chave = (item, nbs)
        par = pares.setdefault(chave, {
            "item_lc116": item,
            "descricao_item_oficial": texto(desc_item),
            "nbs": nbs,
            "descricao_nbs_oficial": texto(desc_nbs),
            "_atividades": OrderedDict(),
            "_indops": OrderedDict(),
            "_cclasstribs": OrderedDict(),
            "linhas_origem": [],
            "_desc_item_variantes": set(),
            "_desc_nbs_variantes": set(),
        })
        par["linhas_origem"].append(r)
        if texto(desc_item):
            par["_desc_item_variantes"].add(texto(desc_item))
        if texto(desc_nbs):
            par["_desc_nbs_variantes"].add(texto(desc_nbs))
        if cod_sn is not None or desc_sn is not None:
            cod = texto(cod_sn)
            par["_atividades"][(cod, texto(desc_sn))] = {
                "cod_ativ_sn": cod, "descricao_ativ_sn": texto(desc_sn)}
            if cod is None or texto(desc_sn) is None:
                lacunas.append({"linha": r, "tipo": "COD_ATIV_SN ou sua "
                                "descrição vazios na fonte", "item": item,
                                "nbs": nbs})
        else:
            lacunas.append({"linha": r, "tipo": "sem COD_ATIV_SN na fonte",
                            "item": item, "nbs": nbs})
        if indop is not None:
            cod_indop = codigo6(indop)
            par["_indops"][(cod_indop, texto(local))] = {
                "cindop": cod_indop,
                "local_incidencia_ibs": texto(local),
                "pressupoe": "operação onerosa com adquirente no País "
                             "(ver regra_cindop_nao_onerosa_exterior)",
            }
        if cclass is not None:
            cod_cc = codigo6(cclass)
            anterior = par["_cclasstribs"].get(cod_cc)
            nome = texto(nome_cclass)
            if anterior is None or (anterior["nome_anexo_viii"] is None
                                    and nome):
                par["_cclasstribs"][cod_cc] = {
                    "cclasstrib": cod_cc, "nome_anexo_viii": nome}
            if nome is None:
                lacunas.append({"linha": r, "tipo": "nome cClassTrib vazio "
                                "na fonte", "item": item, "nbs": nbs,
                                "cclasstrib": cod_cc})
    # Regra de substituição de cIndOp (aba própria da planilha oficial).
    regra = None
    if "REGRA OP NÃO ONE_EXT" in wb.sheetnames:
        ws_r = wb["REGRA OP NÃO ONE_EXT"]

        def cel_r(r, c):
            # Sem expansão de mesclagem aqui: E5:F5 etc. são mesclagens
            # horizontais sobre a célula não onerosa+exterior, que a
            # pesquisa/plano tratam como vazia/incerta. Expandir
            # preencheria 100201/100401/100601 também para exterior por
            # inferência visual - não fazer.
            return ws_r.cell(r, c).value

        substituicoes = []
        # Linhas 5-7: colunas B/C = onerosa (adq. País/exterior),
        # colunas E/F = não onerosa (adq. País/exterior).
        for r in range(5, 8):
            substituicoes.append({
                "cindop_onerosa_adquirente_pais": codigo6(cel_r(r, 2)),
                "cindop_onerosa_adquirente_exterior": codigo6(cel_r(r, 3)),
                "cindop_nao_onerosa_adquirente_pais": codigo6(cel_r(r, 5)),
                "cindop_nao_onerosa_adquirente_exterior":
                    codigo6(cel_r(r, 6)),
            })
        regra = {
            "fonte": "Anexo VIII, aba 'REGRA OP NÃO ONE_EXT'",
            "titulo_oficial": texto(ws_r.cell(1, 1).value),
            "substituicoes_grupos_100x": substituicoes,
            "incerteza": "A célula não onerosa + adquirente no exterior "
                         "está vazia na planilha oficial (mesclagem "
                         "horizontal E:F sobre ela); o código dessa "
                         "combinação NÃO é inferido aqui.",
            "nota": "Só os grupos 100101/100301/100501 têm substituição "
                    "tabelada nesta aba; demais cIndOp da tabela geral "
                    "pressupõem operação onerosa com adquirente no País "
                    "sem regra de substituição publicada no Anexo VIII.",
        }
    contagens = {
        "linhas_fisicas_dados": linhas_fisicas,
        "linhas_uteis": linhas_uteis,
        "linhas_em_branco": linhas_branco,
        "pares_item_x_nbs": len(pares),
        "itens": len({i for i, _ in pares}) + len(itens_sem_par),
        "itens_com_par": len({i for i, _ in pares}),
        "itens_sem_par": len(itens_sem_par),
        "nbs_distintas": len({n for _, n in pares}),
        "cclasstrib_distintos": len({c for p in pares.values()
                                     for c in p["_cclasstribs"]}),
        "cindop_distintos": len({i for p in pares.values()
                                 for i, _ in p["_indops"]}),
    }
    return pares, itens_sem_par, regra, contagens, lacunas


def extrair_snapshot_svrs(html_path):
    """Extrai `var dadosOriginais` da consulta oficial SVRS (Portal DF-e)."""
    html = Path(html_path).read_text(encoding="utf-8", errors="ignore")
    i = html.find("var dadosOriginais = ")
    if i < 0:
        sys.exit("ERRO: 'dadosOriginais' não encontrado no HTML da SVRS")
    dados, _ = json.JSONDecoder().raw_decode(html[i + len("var dadosOriginais = "):])
    codigos = []
    for cst in dados:
        for c in cst.get("ClassificacoesTributarias") or []:
            codigos.append({k: c.get(k) for k in (
                "CodClassTrib", "Cst", "NomeClassTrib", "NomeReduzido",
                "PercRedIbs", "PercRedCbs", "DthPublicacao", "DthIniVig",
                "DthFimVig", "IndNfse", "TipoAliq", "TexUrlLegislacao",
                "TexRegCbs", "TexRegIbs")})
            codigos[-1]["NomeCst"] = cst.get("NomeCst")
    return {
        "fonte": "Portal DF-e SVRS (SEFAZ-RS), consulta oficial da tabela "
                 "de classificação tributária (IT 2025.002)",
        "url_consulta": "https://dfe-portal.svrs.rs.gov.br/DFE/"
                        "TabelaClassificacaoTributaria",
        "extraido_de": str(html_path),
        "sha256_html": sha256(html_path),
        "cst_distintos": len(dados),
        "codigos": sorted(codigos, key=lambda c: c["CodClassTrib"]),
    }


def ler_anexo_b(path):
    wb = _openpyxl().load_workbook(path, data_only=True)
    ws = wb["LISTA.SERV.NAC."]
    por_subitem = {}
    total = 0
    for codigo, item, subitem, desdobro, descricao in ws.iter_rows(
            min_row=2, values_only=True):
        if codigo is None:
            continue
        total += 1
        chave = f"{int(item):02d}.{int(subitem):02d}"
        por_subitem.setdefault(chave, []).append({
            "ctribnac": codigo6(codigo),
            "desdobro_nacional": int(desdobro),
            "descricao_oficial": texto(descricao),
        })
    nbs_validas = set()
    if "LISTA.NBS_v2.0" in wb.sheetnames:
        for codigo, _desc in wb["LISTA.NBS_v2.0"].iter_rows(
                min_row=2, values_only=True):
            if codigo is not None:
                nbs_validas.add(texto(codigo))
    return por_subitem, total, nbs_validas


def artigo_da_url(url):
    if not url:
        return None
    m = re.search(r"#(art\d+[a-z]?)", url.strip())
    return f"LC 214/2025, art. {m.group(1)[3:]}" if m else None


def enxugar(base):
    """Versão enxuta para uso local: manifesto resumido + pares essenciais.

    Descrições oficiais verbatim (CC BY-ND 3.0, com atribuição no
    manifesto); campos de auditoria da geração completa (linhas de
    origem, vigência, URL de legislação) ficam fora desta versão.
    """
    m = base["manifesto"]
    fp = m["fonte_principal"]
    joins = m.get("joins") or {}
    cc = joins.get("cclasstrib_it_2025_002") or {}
    ab = joins.get("anexo_b") or {}
    manifesto = {
        "nome": m["nome"],
        "fonte": fp["documento"],
        "versao_oficial": fp["versao_oficial"],
        "publicada_em": fp["publicada_em"],
        "gerada_em": m["gerada_em"],
        "url_pagina": fp.get("url_pagina"),
        "url_download": fp.get("url_download"),
        "sha256_arquivo_oficial": fp["sha256_arquivo_oficial"],
        "natureza": fp["natureza"],
        "atribuicao": fp["licenca"],
        "joins": {
            "cclasstrib_it_2025_002": {
                "tabela": cc.get("tabela"),
                "versao_it": cc.get("versao_it"),
                "obtido_via": cc.get("obtido_via"),
                "sha256_snapshot": cc.get("sha256_snapshot"),
            },
            "anexo_b": {
                "tabela": ab.get("tabela"),
                "versao": ab.get("versao"),
                "sha256_arquivo": ab.get("sha256_arquivo"),
            },
        },
        "contagens": m["contagens"],
        "alertas_qualidade": (m.get("qualidade") or {}).get("alertas", []),
        "lacunas_na_fonte": (m.get("qualidade") or {}).get("lacunas_na_fonte", []),
        "nota_reducao": (m.get("qualidade") or {}).get("nota_reducao"),
        "nota_cindop": "cIndOp pressupõe operação onerosa com adquirente "
                       "no País.",
        "gerador": m["gerador"],
    }
    pares = []
    for p in base["pares"]:
        pares.append({
            "item": p["item_lc116"],
            "descricao_item": p["descricao_item_oficial"],
            "ctribnac": p.get("ctribnac"),
            "nbs": p["nbs"],
            "descricao_nbs": p["descricao_nbs_oficial"],
            "atividades_sn": p.get("atividades_sn") or [],
            "indops": [{"cindop": i["cindop"],
                        "local_incidencia_ibs": i.get("local_incidencia_ibs")}
                       for i in (p.get("indops") or [])],
            "cclasstribs": [{
                "codigo": c["cclasstrib"],
                "cst": c.get("cst"),
                "nome": c.get("descricao_oficial_it") or c.get("nome_anexo_viii")
                        or c.get("nome_oficial_it"),
                "reducao_ibs_pct": c.get("reducao_ibs_pct"),
                "reducao_cbs_pct": c.get("reducao_cbs_pct"),
                "fundamento": (c.get("fundamento") or {}).get("artigo_lc214")
                              if isinstance(c.get("fundamento"), dict)
                              else c.get("fundamento"),
                "aceito_nfse": c.get("aceito_nfse"),
            } for c in (p.get("cclasstribs") or [])],
            "alternativas_condicionais": bool(
                p.get("alternativas_condicionais")),
        })
    return {
        "manifesto": manifesto,
        "pares": pares,
        # Sem isto, o item sem NBS na fonte (99.01.01) e a regra de
        # substituição de cIndOp sumiam da saída, apesar de contados
        # no manifesto.
        "itens_sem_par": base.get("itens_sem_par") or [],
        "regra_cindop_nao_onerosa_exterior":
            base.get("regra_cindop_nao_onerosa_exterior"),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--anexo-viii", required=True)
    ap.add_argument("--cclasstrib", help="snapshot JSON da SVRS")
    ap.add_argument("--svrs-html", help="HTML da consulta SVRS (extrai e "
                    "salva snapshot em fontes/)")
    ap.add_argument("--anexo-b", help=".xlsx oficial do Anexo B")
    ap.add_argument("--saida", required=True)
    ap.add_argument("--data", default=None,
                    help="data de geração/baixa dos joins (AAAA-MM-DD); "
                         "padrão: hoje")
    args = ap.parse_args()
    if not args.data:
        from datetime import date
        args.data = date.today().isoformat()

    hash_fonte = sha256(args.anexo_viii)
    if hash_fonte != HASH_ANEXO_VIII_V102:
        print(f"AVISO: SHA-256 do Anexo VIII ({hash_fonte}) difere do "
              f"conhecido da v1.02.00 ({HASH_ANEXO_VIII_V102}). Confira se "
              "é versão nova da fonte oficial antes de usar o resultado.")
    pares, itens_sem_par, regra, contagens, lacunas = ler_anexo_viii(
        args.anexo_viii)

    # --- Join cClassTrib (IT 2025.002 via consulta oficial SVRS) ---
    join_cc = None
    tabela_cc = {}
    if args.svrs_html:
        snapshot = extrair_snapshot_svrs(args.svrs_html)
        destino = Path("fontes") / f"cclasstrib-svrs-{args.data}.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(snapshot, ensure_ascii=False,
                                      indent=1), encoding="utf-8")
        args.cclasstrib = str(destino)
        print(f"snapshot SVRS salvo em {destino} "
              f"({len(snapshot['codigos'])} códigos)")
    if args.cclasstrib:
        snapshot = json.loads(Path(args.cclasstrib).read_text("utf-8"))
        tabela_cc = {c["CodClassTrib"]: c for c in snapshot["codigos"]}
        publicacoes = sorted({(c.get("DthPublicacao") or "")[:10]
                              for c in snapshot["codigos"]})
        join_cc = {
            "tabela": "cClassTrib/CST do Informe Técnico 2025.002",
            "versao_it": "1.71 (publicada em 30/10/2026 no Portal NF-e; "
                         "conteúdo conferido na consulta SVRS: 173 códigos, "
                         "18 CST, publicação mais recente em 30/10/2026)",
            "obtido_via": snapshot.get("fonte"),
            "url_consulta": snapshot.get("url_consulta"),
            "arquivo_snapshot": Path(args.cclasstrib).name,
            "sha256_snapshot": sha256(args.cclasstrib),
            "baixado_em": args.data,
            "codigos_na_tabela": len(tabela_cc),
            "datas_publicacao_na_tabela": publicacoes,
            "tentativas": [
                "Portal NF-e (nfe.fazenda.gov.br): lista de Informes "
                "Técnicos confirma IT 2025.002 v1.71 de 30/10/2026, mas o "
                "download direto via curl retornou 'empty reply' "
                "(bloqueio a cliente não-navegador) em 22/12/2026.",
                "Planilha oficial v1.71 também publicada no Portal DF-e "
                "SVRS; a consulta oficial SVRS da mesma tabela foi obtida "
                "e é a fonte deste join (mesmos códigos/reduções).",
            ],
        }

    # --- Join Anexo B (cTribNac) ---
    join_b = None
    ctribnac_por_item, nbs_anexo_b = {}, set()
    if args.anexo_b:
        ctribnac_por_item, total_b, nbs_anexo_b = ler_anexo_b(args.anexo_b)
        join_b = {
            "tabela": "Anexo B - Lista de Serviço Nacional (cTribNac) e "
                      "NBS 2.0, documentação técnica da NFS-e Nacional",
            "versao": "v1.01 (arquivo de 22/01/2026)",
            "url_pagina": "https://www.gov.br/nfse/pt-br/biblioteca/"
                          "documentacao-tecnica/documentacao-atual/"
                          "anexo-b-nbs2-lista-servico-nacional-snnfse-"
                          "v1.01-20260122.xlsx",
            "url_download": "https://www.gov.br/nfse/pt-br/biblioteca/"
                            "documentacao-tecnica/documentacao-atual/"
                            "anexo-b-nbs2-lista-servico-nacional-snnfse-"
                            "v1.01-20260122.xlsx/@@download/file",
            "arquivo": Path(args.anexo_b).name,
            "sha256_arquivo": sha256(args.anexo_b),
            "baixado_em": args.data,
            "ctribnac_na_tabela": total_b,
        }

    alertas = []
    for chave, esperado in ESPERADO_V102.items():
        obtido = {"pares": contagens["pares_item_x_nbs"],
                  "itens": contagens["itens"],
                  "nbs": contagens["nbs_distintas"],
                  "cclasstrib": contagens["cclasstrib_distintos"],
                  "cindop": contagens["cindop_distintos"]}[chave]
        if obtido != esperado:
            alertas.append(f"contagem {chave}={obtido} difere da v1.02.00 "
                           f"conhecida ({esperado}); conferir se é versão "
                           f"nova da fonte antes de publicar")

    saida_pares = []
    sem_join_cc, nao_aceitos_nfse = set(), set()
    for (item, nbs), par in sorted(pares.items()):
        cclasstribs = []
        for cod in sorted(par["_cclasstribs"]):
            entrada = {
                "cclasstrib": cod,
                "cst": cod[:3],
                "nome_anexo_viii": par["_cclasstribs"][cod]["nome_anexo_viii"],
                "nome_oficial_it": None,
                "descricao_oficial_it": None,
                "reducao_ibs_pct": None,
                "reducao_cbs_pct": None,
                "reducao_pct": None,
                "fundamento": None,
                "vigencia": None,
                "aceito_nfse": None,
                "tipo_aliquota_it": None,
                "origem_reducao": None,
            }
            oficial = tabela_cc.get(cod)
            if oficial:
                red_ibs, red_cbs = oficial["PercRedIbs"], oficial["PercRedCbs"]
                entrada.update({
                    "cst": oficial["Cst"],
                    "nome_cst": oficial.get("NomeCst"),
                    "nome_oficial_it": oficial["NomeReduzido"],
                    "descricao_oficial_it": oficial["NomeClassTrib"],
                    "reducao_ibs_pct": red_ibs,
                    "reducao_cbs_pct": red_cbs,
                    # Só um percentual único quando IBS e CBS coincidem;
                    # divergência (ex.: 200025) fica explícita nos dois.
                    "reducao_pct": red_ibs if red_ibs == red_cbs else None,
                    "fundamento": {
                        "artigo_lc214": artigo_da_url(
                            oficial["TexUrlLegislacao"]),
                        "url_legislacao": (oficial["TexUrlLegislacao"]
                                           or "").strip() or None,
                    },
                    "vigencia": {
                        "inicio": (oficial["DthIniVig"] or "")[:10] or None,
                        "fim": (oficial["DthFimVig"] or "")[:10] or None,
                    },
                    "aceito_nfse": oficial["IndNfse"],
                    "tipo_aliquota_it": oficial["TipoAliq"],
                    "origem_reducao": "tabela cClassTrib IT 2025.002 "
                                      "v1.71 via consulta oficial SVRS "
                                      f"(baixada em {args.data})",
                })
                if not oficial["IndNfse"]:
                    nao_aceitos_nfse.add(cod)
            elif join_cc:
                sem_join_cc.add(cod)
            cclasstribs.append(entrada)
        ctribnac = ctribnac_por_item.get(item) if join_b else None
        registro = {
            "item_lc116": item,
            "descricao_item_oficial": par["descricao_item_oficial"],
            "ctribnac": ctribnac,
            "nbs": nbs,
            "descricao_nbs_oficial": par["descricao_nbs_oficial"],
            "atividades_sn": sorted(par["_atividades"].values(),
                                    key=lambda a: (a["cod_ativ_sn"] or "")),
            "indops": sorted(par["_indops"].values(),
                             key=lambda i: i["cindop"]),
            "cclasstribs": cclasstribs,
            "alternativas_condicionais": len(cclasstribs) > 1,
            "linhas_origem_anexo_viii": par["linhas_origem"],
        }
        if join_b and ctribnac is None:
            registro["ctribnac_nota"] = (
                "Sem cTribNac no Anexo B v1.01 para este item (códigos "
                "99.xx.xx de operação só IBS/CBS não constam da Lista de "
                "Serviço Nacional, exceto 99.01.01); não inferido.")
        if len(par["_desc_item_variantes"]) > 1:
            registro["descricao_item_variantes"] = sorted(
                par["_desc_item_variantes"])
        if len(par["_desc_nbs_variantes"]) > 1:
            registro["descricao_nbs_variantes"] = sorted(
                par["_desc_nbs_variantes"])
        if not registro["indops"] or not cclasstribs:
            alertas.append(f"par {item} x {nbs} sem INDOP ou sem "
                           f"cClassTrib na fonte")
        saida_pares.append(registro)

    if sem_join_cc:
        alertas.append("cClassTrib do Anexo VIII sem correspondência na "
                       f"tabela IT: {sorted(sem_join_cc)} (redução null)")
    if nao_aceitos_nfse:
        alertas.append("cClassTrib sugeridos pelo Anexo VIII mas com "
                       "indNFSe=false na tabela IT v1.71 (quarentena, não "
                       f"exibir como código de NFS-e): "
                       f"{sorted(nao_aceitos_nfse)}")
    if nbs_anexo_b:
        fora = sorted({p["nbs"] for p in saida_pares} - nbs_anexo_b)
        contagens["nbs_fora_da_lista_anexo_b"] = len(fora)
        if fora:
            alertas.append(f"NBS do Anexo VIII fora da LISTA.NBS_v2.0 do "
                           f"Anexo B: {fora}")

    manifesto = {
        "nome": "correlacao-lc116-nbs",
        "descricao": "Base de serviço exato: item LC 116 (ou 99.xx.xx) x "
                     "NBS x cIndOp x cClassTrib/CST, com redução e "
                     "fundamento por join oficial.",
        "fonte_principal": {
            "documento": "Anexo VIII - Tabela de Correlação, documentação "
                         "técnica RTC do Portal da NFS-e",
            "versao_oficial": "1.02.00",
            "publicada_em": "2026-10-26",
            "url_pagina": "https://www.gov.br/nfse/pt-br/biblioteca/"
                          "documentacao-tecnica/rtc/"
                          "anexo_viii-tabela-correlacao-v01-02-00-"
                          "20261026.xlsx",
            "url_download": "https://www.gov.br/nfse/pt-br/biblioteca/"
                            "documentacao-tecnica/rtc/"
                            "anexo_viii-tabela-correlacao-v01-02-00-"
                            "20261026.xlsx/@@download/file",
            "arquivo": Path(args.anexo_viii).name,
            "sha256_arquivo_oficial": sha256(args.anexo_viii),
            "natureza": "preliminar/orientativa, não vinculante, sem regra "
                        "de validação baseada nela (aviso na página RTC: "
                        "'trabalho inicial, ainda em desenvolvimento. Não "
                        "há regras de negócio baseadas nele nos ambientes "
                        "do Piloto RTC e de Produção')",
            "licenca": "CC BY-ND 3.0 (rodapé do Portal da NFS-e): "
                       "descrições oficiais verbatim, com atribuição; "
                       "camadas próprias separadas deste arquivo",
        },
        "joins": {"cclasstrib_it_2025_002": join_cc, "anexo_b": join_b},
        "contagens": contagens,
        "qualidade": {
            "alertas": alertas,
            "lacunas_na_fonte": lacunas,
            "nota_reducao": "reducao_pct só é percentual único quando IBS "
                            "e CBS coincidem; caso contrário vale "
                            "reducao_ibs_pct/reducao_cbs_pct. Redução 0% "
                            "não significa tributação integral (isenção, "
                            "regime específico e documento informativo "
                            "também têm 0%); redução 100% é alíquota zero "
                            "via CST 200. Ler sempre com CST e nome.",
        },
        "gerada_em": args.data,
        "gerador": "gerar-base-servicos.py (openpyxl; expansão das mesclagens por "
                   "bloco + agrupamento por par item x NBS)",
    }
    base = enxugar({
        "manifesto": manifesto,
        "itens_sem_par": itens_sem_par,
        "regra_cindop_nao_onerosa_exterior": regra,
        "pares": saida_pares,
    })
    Path(args.saida).parent.mkdir(parents=True, exist_ok=True)
    Path(args.saida).write_text(
        json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(contagens, ensure_ascii=False, indent=1))
    for alerta in alertas:
        print("ALERTA:", alerta)
    print(f"base escrita em {args.saida} ({len(saida_pares)} pares)")


if __name__ == "__main__":
    main()
