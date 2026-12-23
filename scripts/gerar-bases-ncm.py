#!/usr/bin/env python3
"""Gera as bases auditáveis cClassTrib (IT 2025.002 v1.71) e NCM x LC 214.

Fontes (baixadas fora do repo, passadas por caminho):
  1. Calculadora de Tributos da RFB, código aberto MIT (Portaria Cotec
     342/2026, SEM efeito vinculante): clone do repositório oficial
     ReceitaFederal/calculadora-rtc-regime-regular. O estado válido é o
     banco após TODAS as migrações Flyway (a semente B0001 ainda traz o
     Anexo XIV, revogado pela LC 227/2026; migrações posteriores deletam
     os vínculos de medicamentos-zero). Este script aplica as migrações
     em SQLite em memória — não executa o código Java da Calculadora.
  2. NCM vigente do Siscomex Classif (JSON oficial): só valida
     existência/descrição do código de 8 dígitos; nunca expande prefixo
     legal em lista congelada.
  3. correlação LC 116 x NBS gerada localmente por gerar-base-servicos.py
     (opcional; join cClassTrib IT v1.71 via consulta SVRS): conferência
     cruzada de código/redução/fundamento e nome_it longo. Sem ela, a
     geração segue e nome_it sai null — nunca estimado. O JSON derivado
     do Anexo VIII (CC BY-ND 3.0) não é distribuído neste repositório.

Saídas (data/bases/):
  cclasstrib-it-2025.002-v1.71.json   173 códigos (170 vigentes + 3
                                      encerrados), 18 CST
  ncm-lc214.v<data>.json              itens de anexo de bens, vínculos
                                      prefixo+exceção, camada IS,
                                      descrições NCM vigentes, quarentena
  manifesto-bases.json                fontes, versões, hashes SHA-256
                                      das fontes e das bases geradas,
                                      contagens, quarentena, alertas

Uso (a partir da raiz deste repositório):
  python3 scripts/gerar-bases-ncm.py \
    --calculadora /caminho/calculadora-rtc-regime-regular \
    --calculadora-commit 0d4b073da96db8d015e50736d1552bbc7623224e \
    --ncm-vigente /caminho/ncm-vigente-siscomex-2026-12-22.json \
    --data 2026-12-22

Só biblioteca padrão. Divergência estrutural aborta (exit != 0) em vez de
publicar base errada com cara de certa.
"""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

ANEXOS_BENS = ["I", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XV"]
# Artigo da LC 214 que rege cada anexo de bens (texto compilado com
# LC 227/2026). O texto do item vem da Calculadora.
ARTIGO_ANEXO = {
    "I": "125", "IV": "131", "V": "132", "VI": "133, § 1º", "VII": "135",
    "VIII": "136", "IX": "138", "X": "139", "XI": "142", "XII": "144, I",
    "XIII": "145, I", "XV": "148",
}
# Vínculos em quarentena: divergência aparente lei x Calculadora, nunca
# publicados como resposta (plano §4.2). Chave: (prefixo, anexo, item).
QUARENTENA = {
    ("23032000", "X", "11"): "item 11 do Anexo X é cessão de direitos de autor jornalísticos (serviço); vínculo NCM 2303.20.00 com cClassTrib 200038 (Anexo IX) é incompatível com o item — aguardando revisão fiscal",
    ("23033000", "X", "11"): "item 11 do Anexo X é cessão de direitos de autor jornalísticos (serviço); vínculo NCM 2303.30.00 com cClassTrib 200038 (Anexo IX) é incompatível com o item — aguardando revisão fiscal",
}


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return sha256_bytes(Path(p).read_bytes())


def aplicar_migracoes(clone: Path):
    """Aplica B0001 + V0002..V0074 em SQLite em memória.

    FK desligada durante a carga (a ordem das migrações pressupõe o
    Flyway; com FK ligada a V0011 falha) e conferida ao final com
    PRAGMA foreign_key_check — violação aborta.
    afterMigrate.sql não é aplicado: só recria tabelas de alíquota
    (ALIQUOTA_AD_REM/AD_VALOREM) e falha no SQLite 3.45 (CASE em CHECK);
    registrado no manifesto.
    """
    sql_dir = clone / "flyway" / "sql"
    arquivos = [sql_dir / "criacao" / "B0001__sistema_tributario_completo.sql"]
    arquivos += sorted((sql_dir / "manutencao").glob("V*.sql"))
    if len(arquivos) < 70:
        sys.exit(f"clone incompleto: {len(arquivos)} arquivos SQL em {sql_dir}")
    con = sqlite3.connect(":memory:")
    con.execute("PRAGMA foreign_keys=OFF")
    hashes = {}
    for f in arquivos:
        sql = f.read_text(encoding="utf-8", errors="replace")
        hashes[f.name] = sha256_bytes(sql.encode("utf-8"))
        sql = "\n".join(
            l for l in sql.splitlines() if "foreign_keys" not in l.lower()
        )
        try:
            con.executescript(sql)
            con.commit()
        except Exception as e:  # noqa: BLE001
            sys.exit(f"migração {f.name} falhou: {e}")
    violacoes = con.execute("PRAGMA foreign_key_check").fetchall()
    if violacoes:
        sys.exit(f"foreign_key_check com {len(violacoes)} violações após migrações")
    return con, hashes


def extrair_cclasstrib(con, correlacao):
    con.row_factory = sqlite3.Row
    # IBS/CBS: SITR_ID 1..18 (inicio 2026). SITR_ID >= 19 é o namespace do
    # Imposto Seletivo (códigos 000001 etc. com outro significado) — fora.
    linhas = con.execute(
        """
        SELECT c.CLTR_ID, c.CLTR_CD, c.CLTR_DESCRICAO, c.CLTR_NOMENCLATURA,
               c.CLTR_TMES_ID, c.CLTR_INICIO_VIGENCIA, c.CLTR_FIM_VIGENCIA,
               c.CLTR_DATA_ATUALIZACAO, s.SITR_CD, s.SITR_DESCRICAO,
               f.FDLG_TEXTO_CURTO
        FROM CLASSIFICACAO_TRIBUTARIA c
        JOIN SITUACAO_TRIBUTARIA s ON s.SITR_ID = c.CLTR_SITR_ID
        LEFT JOIN FUNDAMENTACAO_CLASSIFICACAO fc ON fc.FDCL_CLTR_ID = c.CLTR_ID
        LEFT JOIN FUNDAMENTACAO_LEGAL f ON f.FDLG_ID = fc.FDCL_FDLG_ID
        WHERE c.CLTR_SITR_ID <= 18
        ORDER BY c.CLTR_CD
        """
    ).fetchall()
    # Nome longo do IT (snapshot SVRS) só existe p/ os 32 códigos da correlação.
    nome_it = {}
    reducao_corr = {}
    # Só usa nome/redução da correlação se ela veio com o join SVRS
    # (snapshot registrado): sem join, o nome seria o texto verbatim do
    # Anexo VIII (CC BY-ND), que não entra em base distribuível.
    join_svrs = ((correlacao.get("manifesto", {}).get("joins", {})
                  .get("cclasstrib_it_2025_002", {}) or {})
                 .get("sha256_snapshot"))
    if join_svrs:
        for par in correlacao.get("pares", []):
            for c in par.get("cclasstribs", []):
                if c.get("reducao_ibs_pct") is None:
                    continue
                nome_it[c["codigo"]] = c["nome"]
                reducao_corr[c["codigo"]] = (c.get("reducao_ibs_pct"), c.get("reducao_cbs_pct"))
    codigos = []
    alertas = []
    for r in linhas:
        red = {
            tbto: valor
            for tbto, valor in con.execute(
                "SELECT PERE_TBTO_ID, PERE_VALOR FROM PERCENTUAL_REDUCAO WHERE PERE_CLTR_ID=?",
                (r["CLTR_ID"],),
            )
        }
        # TBTO: 2=CBS, 3=IBS estadual, 4=IBS municipal.
        reducao_cbs = red.get(2, 0.0)
        reducao_ibs = red.get(3, 0.0)
        if red.get(4, reducao_ibs) != reducao_ibs:
            alertas.append(f"{r['CLTR_CD']}: redução IBS estadual != municipal ({red})")
        vigente = not r["CLTR_FIM_VIGENCIA"] or r["CLTR_FIM_VIGENCIA"] > "2026-01-01"
        entrada = {
            "codigo": r["CLTR_CD"],
            "cst": r["SITR_CD"],
            "cst_descricao": r["SITR_DESCRICAO"],
            "nome": r["CLTR_DESCRICAO"].strip(),
            "nome_it": nome_it.get(r["CLTR_CD"]),
            "reducao_ibs_pct": reducao_ibs,
            "reducao_cbs_pct": reducao_cbs,
            "fundamento": (r["FDLG_TEXTO_CURTO"] or "").strip() or None,
            "nomenclatura": r["CLTR_NOMENCLATURA"],
            "tomador_especifico_id": r["CLTR_TMES_ID"],
            "vigencia_inicio": r["CLTR_INICIO_VIGENCIA"],
            "vigencia_fim": r["CLTR_FIM_VIGENCIA"],
            "vigente": vigente,
            "data_atualizacao_fonte": r["CLTR_DATA_ATUALIZACAO"],
        }
        codigos.append(entrada)
        # Conferência cruzada com o join SVRS da correlação.
        if r["CLTR_CD"] in reducao_corr:
            ri, rc = reducao_corr[r["CLTR_CD"]]
            if (ri, rc) != (reducao_ibs, reducao_cbs):
                alertas.append(
                    f"{r['CLTR_CD']}: redução Calculadora IBS {reducao_ibs}/CBS {reducao_cbs} "
                    f"!= join SVRS IBS {ri}/CBS {rc}"
                )
    csts = [
        {"cst": r["SITR_CD"], "descricao": r["SITR_DESCRICAO"]}
        for r in con.execute(
            "SELECT SITR_CD, SITR_DESCRICAO FROM SITUACAO_TRIBUTARIA WHERE SITR_ID<=18 ORDER BY SITR_CD"
        )
    ]
    # Asserções estruturais do IT v1.71 (173 códigos, 170 vigentes, 18 CST).
    assert len(codigos) == 173, f"cClassTrib: {len(codigos)} != 173"
    assert sum(c["vigente"] for c in codigos) == 170, "vigentes != 170"
    assert len(csts) == 18, f"CST: {len(csts)} != 18"
    assert len({c["codigo"] for c in codigos}) == 173, "código duplicado"
    # 210001/210002/210003 e 222002 NÃO existem no IT v1.71 (vieram de
    # tabela secundária no catálogo antigo — D13). Se um dia existirem,
    # este assert obriga revisão humana em vez de publicação silenciosa.
    for ausente in ("210001", "210002", "210003", "222002"):
        assert ausente not in {c["codigo"] for c in codigos}, f"{ausente} passou a existir: revisar D13"
    return codigos, csts, alertas


def extrair_ncm(con, cclasstrib_por_codigo):
    con.row_factory = sqlite3.Row
    itens = {}
    for r in con.execute(
        "SELECT ANXO_NUMERO, ANXO_NUMERO_ITEM, ANXO_TEXTO_ITEM FROM ANEXO ORDER BY ANXO_NUMERO, ANXO_NUMERO_ITEM"
    ):
        if r["ANXO_NUMERO"] not in ANEXOS_BENS:
            continue
        itens[f"{r['ANXO_NUMERO']}-{r['ANXO_NUMERO_ITEM']}"] = {
            "id": f"{r['ANXO_NUMERO']}-{r['ANXO_NUMERO_ITEM']}",
            "anexo": r["ANXO_NUMERO"],
            "item": r["ANXO_NUMERO_ITEM"],
            "artigo": ARTIGO_ANEXO[r["ANXO_NUMERO"]],
            "texto_item": (r["ANXO_TEXTO_ITEM"] or "").strip(),
        }
    # Vínculos: a Calculadora repete a linha do vínculo uma vez por
    # exceção; fundir por (prefixo, anexo, item, cClassTrib) unindo exceções.
    fundidos = {}
    quarentena = []
    for r in con.execute(
        """
        SELECT n.NCMA_ID, n.NCMA_NCM_CD, c.CLTR_CD, a.ANXO_NUMERO, a.ANXO_NUMERO_ITEM
        FROM NCM_APLICAVEL n
        JOIN CLASSIFICACAO_TRIBUTARIA c ON c.CLTR_ID = n.NCMA_CLTR_ID
        JOIN ANEXO a ON a.ANXO_ID = n.NCMA_ANXO_ID
        """
    ):
        if r["ANXO_NUMERO"] == "XIV":
            sys.exit("vínculo do Anexo XIV (revogado) presente após migrações")
        if r["ANXO_NUMERO"] not in ANEXOS_BENS:
            continue
        chave = (r["NCMA_NCM_CD"], r["ANXO_NUMERO"], r["ANXO_NUMERO_ITEM"], r["CLTR_CD"])
        exc = [
            x[0]
            for x in con.execute(
                "SELECT ENCM_NCM_CD FROM EXCECAO_NCM_APLICAVEL WHERE ENCM_NCMA_ID=?",
                (r["NCMA_ID"],),
            )
        ]
        if (r["NCMA_NCM_CD"], r["ANXO_NUMERO"], r["ANXO_NUMERO_ITEM"]) in QUARENTENA:
            quarentena.append(
                {
                    "prefixo_ncm": r["NCMA_NCM_CD"],
                    "anexo": r["ANXO_NUMERO"],
                    "item": r["ANXO_NUMERO_ITEM"],
                    "cclasstrib": r["CLTR_CD"],
                    "motivo": QUARENTENA[(r["NCMA_NCM_CD"], r["ANXO_NUMERO"], r["ANXO_NUMERO_ITEM"])],
                }
            )
            continue
        atual = fundidos.setdefault(
            chave,
            {
                "prefixo_ncm": r["NCMA_NCM_CD"],
                "anexo_item_id": f"{r['ANXO_NUMERO']}-{r['ANXO_NUMERO_ITEM']}",
                "cclasstrib": r["CLTR_CD"],
                "excecoes": set(),
            },
        )
        atual["excecoes"].update(exc)
    vinculos = []
    for v in fundidos.values():
        cc = cclasstrib_por_codigo.get(v["cclasstrib"])
        if not cc:
            sys.exit(f"vínculo com cClassTrib fora da tabela IT: {v}")
        vinculos.append(
            {
                "prefixo_ncm": v["prefixo_ncm"],
                "anexo_item_id": v["anexo_item_id"],
                "cclasstrib": v["cclasstrib"],
                "cst": cc["cst"],
                "reducao_ibs_pct": cc["reducao_ibs_pct"],
                "reducao_cbs_pct": cc["reducao_cbs_pct"],
                "excecoes": sorted(v["excecoes"]),
            }
        )
    vinculos.sort(key=lambda v: (v["anexo_item_id"], v["prefixo_ncm"], v["cclasstrib"]))
    # Camada Imposto Seletivo (Anexo XVII): prefixos dos vínculos IS da
    # Calculadora (namespace próprio, SITR_ID>=19). Sem alíquota: a lei
    # ordinária/MP não foi conferida em fonte primária (pesquisa §11).
    is_prefixos = sorted(
        {
            r[0]
            for r in con.execute(
                """
                SELECT DISTINCT n.NCMA_NCM_CD FROM NCM_APLICAVEL n
                JOIN CLASSIFICACAO_TRIBUTARIA c ON c.CLTR_ID = n.NCMA_CLTR_ID
                WHERE c.CLTR_SITR_ID > 18
                """
            )
        }
    )
    # Asserções dos casos-emblema.
    assert any(v["prefixo_ncm"] == "96190000" and v["anexo_item_id"] == "VIII-7" for v in vinculos)
    assert any("07095" in v["excecoes"] and v["anexo_item_id"] == "XV-2" for v in vinculos)
    assert not any(v["cclasstrib"] in ("200009", "200010") for v in vinculos), (
        "medicamento-zero com vínculo NCM: Anexo XIV ressuscitou"
    )
    return list(itens.values()), vinculos, quarentena, is_prefixos


def extrair_ncm_vigente(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    descricoes = {}
    posicoes = {}
    for n in d["Nomenclaturas"]:
        codigo = n["Codigo"].replace(".", "")
        descricao = re.sub(r"<[^>]+>", "", n["Descricao"]).strip()
        if len(codigo) == 8:
            descricoes[codigo] = descricao
        elif len(codigo) == 4:
            posicoes[codigo] = descricao
    return {
        "ato": d.get("Ato"),
        "vigente_em": d.get("Data_Ultima_Atualizacao_NCM"),
        "descricoes_8dig": descricoes,
        "descricoes_posicao": posicoes,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calculadora", required=True)
    ap.add_argument("--calculadora-commit", default=None)
    ap.add_argument("--ncm-vigente", required=True)
    ap.add_argument("--correlacao", default="data/correlacao_lc116_nbs.json")
    ap.add_argument("--saida-dir", default="data/bases")
    ap.add_argument("--data", required=True, help="data da geração AAAA-MM-DD (determinística)")
    args = ap.parse_args()

    clone = Path(args.calculadora)
    corr_path = Path(args.correlacao) if args.correlacao else None
    if corr_path and corr_path.exists():
        correlacao = json.loads(corr_path.read_text(encoding="utf-8"))
    else:
        print("AVISO: correlação local ausente; nome_it sai null e sem "
              "conferência cruzada SVRS (gere com gerar-base-servicos.py).")
        correlacao = {"pares": [], "manifesto": {}}
    con, hashes_sql = aplicar_migracoes(clone)
    codigos, csts, alertas = extrair_cclasstrib(con, correlacao)
    por_codigo = {c["codigo"]: c for c in codigos}
    itens, vinculos, quarentena, is_prefixos = extrair_ncm(con, por_codigo)
    ncm_vigente = extrair_ncm_vigente(args.ncm_vigente)

    saida = Path(args.saida_dir)
    saida.mkdir(parents=True, exist_ok=True)
    fontes = [
        {
            "tipo": "calculadora-rfb",
            "descricao": "Calculadora de Tributos da RFB (regime regular), tabelas ANEXO/NCM_APLICAVEL/EXCECAO_NCM_APLICAVEL/CLASSIFICACAO_TRIBUTARIA após todas as migrações Flyway",
            "versao": "1.7.3 (CHANGELOG 26/11/2026)",
            "commit": args.calculadora_commit,
            "licenca": "MIT (Portaria Cotec nº 342/2026), sem efeito vinculante ou normativo",
            "sha256_migracoes": sha256_bytes(
                json.dumps(hashes_sql, sort_keys=True).encode("utf-8")
            ),
            "migracoes_aplicadas": len(hashes_sql),
            "nota": "afterMigrate.sql não aplicado (só tabelas de alíquota; incompatível com SQLite 3.45). Semente B0001 isolada NÃO é estado válido: contém Anexo XIV revogado.",
        },
        {
            "tipo": "cclasstrib-it",
            "descricao": "Tabela cClassTrib/CST do Informe Técnico 2025.002, via tabelas da Calculadora (migração V0073, nova tabela 30/10/2026) e conferência cruzada com o join SVRS da correlação LC 116 x NBS",
            "versao": "2025.002 v1.71 (30/10/2026)",
            "sha256_snapshot_svrs": (correlacao.get("manifesto", {}).get("joins", {})
                .get("cclasstrib_it_2025_002", {}).get("sha256_snapshot")),
        },
        {
            "tipo": "lei",
            "descricao": "LC 214/2025 compilada (com LC 227/2026): anexos de bens I, IV, V, VI, VII, VIII, IX, X, XI, XII, XIII, XV; Anexo XIV revogado; arts. 125-149",
            "consultada_em": "2026-12-22",
            "nota": "texto dos itens via tabela ANEXO da Calculadora; contagens conferidas contra o compilado (I=26, IV=105, V=26 subitens, VI=81, VII=17, VIII=7, IX=35, X=57, XI=44 subitens, XII=17, XIII=6, XV=6) — divergências de contagem registradas em alertas, não corrigidas em silêncio",
        },
        {
            "tipo": "ncm-vigente",
            "descricao": "NCM vigente, Siscomex Classif (download JSON oficial)",
            "ato": ncm_vigente["ato"],
            "vigente_em": ncm_vigente["vigente_em"],
            "sha256_arquivo": sha256_file(args.ncm_vigente),
        },
    ]
    # Contagens lei x Calculadora (divergência = alerta, nunca silêncio).
    contagem_itens = Counter(i["anexo"] for i in itens)
    esperado_lei = {"I": 26, "IV": 105, "VI": 81, "VII": 17, "VIII": 7, "XV": 6}
    for anexo, esperado in esperado_lei.items():
        if contagem_itens.get(anexo) != esperado:
            alertas.append(f"Anexo {anexo}: {contagem_itens.get(anexo)} itens na Calculadora != {esperado} contados na lei compilada")
    alertas.append(
        "Anexos V (24 linhas), IX (34), X (51), XI (35), XII (19), XIII (7) na Calculadora contam subitens de forma distinta da lei (V=26 subitens, IX=35, X=57, XI=44 subitens, XII=17, XIII=6): itens de serviço e subitens agrupados explicam parte; conferência item a item é revisão fiscal pendente"
    )
    alertas.append(
        "Anexo I item 26 (fórmulas dietoterápicas p/ erros inatos, 2106.90.90, zero) coexiste com Anexo VI (60%): descrição decide; plano §4.5 caso 9 previa só VI — base mostra os dois"
    )

    base_cclass = {
        "base": {
            "nome": "cclasstrib-it-2025.002",
            "versao_oficial": "v1.71",
            "publicada_em": "2026-10-30",
            "gerada_em": args.data,
            "fontes": fontes[:2],
            "natureza": "tabela de classificação tributária IBS/CBS; nome curto da Calculadora RFB, nome_it longo do snapshot SVRS quando disponível (32 códigos da correlação)",
        },
        "csts": csts,
        "codigos": codigos,
    }
    base_ncm = {
        "base": {
            "nome": "ncm-lc214",
            "versao": args.data.replace("-", "."),
            "gerada_em": args.data,
            "fontes": fontes,
            "natureza": "vínculo operacional prefixo+exceção da Calculadora RFB (MIT, sem efeito vinculante) conferido contra os anexos da LC 214 compilada; condição de comprador/destinação/registro e descrição restritiva decidem — ver curadoria-ncm.json",
            "cobertura": "anexos de bens I, IV, V, VI, VII, VIII, IX, X, XI, XII, XIII, XV; camada IS (Anexo XVII) só como alerta de prefixo, sem alíquota; medicamentos-zero sem vínculo (lista de 120 dias não localizada); monofásico/ZFM/importação não decidíveis por NCM",
        },
        "anexo_itens": sorted(itens, key=lambda i: (ANEXOS_BENS.index(i["anexo"]), i["item"])),
        "vinculos": vinculos,
        "imposto_seletivo_prefixos": is_prefixos,
        "ncm_vigente": {
            "ato": ncm_vigente["ato"],
            "vigente_em": ncm_vigente["vigente_em"],
            "descricoes_8dig": ncm_vigente["descricoes_8dig"],
            "descricoes_posicao": ncm_vigente["descricoes_posicao"],
        },
        "quarentena": quarentena,
    }

    arquivos = {}
    for nome, conteudo in [
        ("cclasstrib-it-2025.002-v1.71.json", base_cclass),
        (f"ncm-lc214.v{args.data.replace('-', '.')}.json", base_ncm),
    ]:
        texto = json.dumps(conteudo, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
        (saida / nome).write_text(texto, encoding="utf-8")
        arquivos[nome] = {"sha256": sha256_bytes(texto.encode("utf-8")), "bytes": len(texto.encode("utf-8"))}

    manifesto = {
        "gerado_em": args.data,
        "gerador": "scripts/gerar-bases-ncm.py",
        "bases": {
            "cclasstrib": {
                "arquivo": "cclasstrib-it-2025.002-v1.71.json",
                "versao": "IT 2025.002 v1.71 (30/10/2026)",
                **arquivos["cclasstrib-it-2025.002-v1.71.json"],
                "contagens": {"codigos": len(codigos), "vigentes": sum(c["vigente"] for c in codigos), "csts": len(csts)},
            },
            "ncm_lc214": {
                "arquivo": f"ncm-lc214.v{args.data.replace('-', '.')}.json",
                "versao": args.data.replace("-", "."),
                **arquivos[f"ncm-lc214.v{args.data.replace('-', '.')}.json"],
                "contagens": {
                    "anexo_itens": len(itens),
                    "itens_por_anexo": dict(sorted(contagem_itens.items())),
                    "vinculos": len(vinculos),
                    "prefixos_distintos": len({v["prefixo_ncm"] for v in vinculos}),
                    "excecoes": sum(len(v["excecoes"]) for v in vinculos),
                    "is_prefixos": len(is_prefixos),
                    "ncm_8dig_vigentes": len(ncm_vigente["descricoes_8dig"]),
                    "quarentena": len(quarentena),
                },
            },
            "correlacao_lc116_nbs": {
                "arquivo": None,
                "distribuicao": ("NÃO distribuído neste repositório: o Anexo VIII é CC BY-ND 3.0 e o JSON "
                    "derivado não é redistribuído. Gere localmente com scripts/gerar-base-servicos.py a partir "
                    "da fonte oficial abaixo; o arquivo gerado fica fora do versionamento (.gitignore)."),
                "versao": "Anexo VIII v1.02.00 (2026-10-26)",
                "fonte_oficial": "Anexo VIII - Tabela de Correlação, documentação técnica RTC do Portal da NFS-e",
                "url_pagina": "https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc/anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx",
                "url_download": "https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc/anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx/@@download/file",
                "sha256_arquivo_oficial": "12cc80bc92687856b47e961b98cdbaa3f8cae568c099b3ef71994e73482ac7d0",
                "licenca_fonte": "CC BY-ND 3.0 (rodapé do Portal da NFS-e) — ver NOTICE",
                "natureza": "preliminar/orientativa, não vinculante",
                "contagens_da_geracao_local_de_referencia": correlacao.get("manifesto", {}).get("contagens"),
            },
        },
        "fontes": fontes,
        "quarentena": quarentena,
        "alertas": alertas,
        "publicacao": "bases preliminares e não vinculantes; atualização exige revisão fiscal humana antes de qualquer uso — ver README (limites) e NOTICE (licenças e atribuições)",
    }
    (saida / "manifesto-bases.json").write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifesto["bases"], ensure_ascii=False, indent=1))
    print("alertas:", len(alertas))
    for a in alertas:
        print(" -", a)


if __name__ == "__main__":
    main()
