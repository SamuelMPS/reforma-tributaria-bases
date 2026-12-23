# reforma-tributaria-bases

Bases oficiais versionadas da Reforma Tributária do consumo, com
manifesto, hash, geradores, verificador e casos-ouro. Grátis, sem conta,
sem hospedagem: baixe, rode na sua máquina e confira você mesmo.

> **Não é parecer fiscal.** Ferramenta educacional e de apoio. Não
> substitui contador nem a legislação vigente. Bases preliminares e não
> vinculantes, nas versões abaixo. Sem garantia (ver `LICENSE` e
> `NOTICE`).

## O problema

A partir de **01/03/2027** a cobrança do IBS/CBS entra no documento
fiscal com códigos novos (CST, cClassTrib, NBS, cIndOp), e a pergunta
"qual código e qual redução valem para o meu produto/serviço?" depende
de tabelas oficiais que mudam, têm versão e nem sempre decidem sozinhas.
Este repositório junta essas tabelas com proveniência e hash, declara o
que elas **não** decidem e permite conferir cada número com casos-ouro —
para você se preparar antes do prazo, sem chute.

## O que faz — e o que não faz (limites)

**Faz:**

- **NCM × LC 214** (`data/bases/ncm-lc214.v2026.12.22.json`): 412 itens
  de anexo de bens (I, IV, V, VI, VII, VIII, IX, X, XI, XII, XIII, XV),
  906 vínculos prefixo+exceção, 444 prefixos, 72 exceções e descrições
  das 10.516 NCM de 8 dígitos vigentes. Consulta em `src/bases.mjs`
  (`consultarNcm`, `buscarNcm`, `resolverMercadoria`): redução só com
  descrição e condições confirmadas por você; percentual nunca presumido.
- **cClassTrib IT 2025.002 v1.71**
  (`data/bases/cclasstrib-it-2025.002-v1.71.json`): 173 códigos
  (170 vigentes), 18 CST, redução IBS/CBS e fundamento por código.
- **Curadoria própria** (`data/bases/curadoria-ncm.json`): condições por
  anexo, perguntas que resolvem o enquadramento e regras sem anexo,
  separada dos dados oficiais.
- **Manifesto com hash** (`data/bases/manifesto-bases.json`), **geradores**
  (`scripts/gerar-bases-ncm.py`, `scripts/gerar-base-servicos.py`),
  **verificador** (`scripts/verificar-bases.mjs`) e **casos-ouro**
  (`test/bases.test.mjs`).
- **Correlação LC 116 × NBS (Anexo VIII)**: só o gerador e as instruções
  para gerar localmente — o JSON derivado **não é distribuído** (ver
  limites e `NOTICE`, seção 5).

**Não faz — limites declarados:**

- **Quarentena de 2 vínculos:** NCM 2303.20.00 e 2303.30.00 ligadas ao
  item 11 do Anexo X (cessão de direitos de autor jornalísticos,
  serviço) com cClassTrib 200038 (Anexo IX) são incompatíveis com o item
  e ficam em quarentena no manifesto, aguardando revisão fiscal. Não são
  resposta.
- **Divergências de contagem lei × Calculadora:** os Anexos V, IX, X, XI,
  XII e XIII contam subitens de forma distinta na Calculadora e na lei
  compilada (ex.: XI com 35 linhas × 44 subitens). As divergências estão
  registradas nos alertas do manifesto, não corrigidas em silêncio;
  conferência item a item é revisão fiscal pendente.
- **Não decidíveis por código:** Imposto Seletivo (camada separada, sem
  alíquota nesta base), Zona Franca de Manaus/Áreas de Livre Comércio,
  regime monofásico de combustíveis e remessa RTS aparecem como alerta
  e "não decidível", nunca como resultado fechado. Idem importação com
  regime aduaneiro especial e automóvel PCD/taxista (arts. 149–156).
- **Medicamento-zero nunca automático:** a alíquota zero do art. 146
  depende de linha de cuidado, registro sanitário e da lista do ato
  conjunto MF/CGIBS (120 dias), não localizada em fonte primária em
  22/12/2026. Nesta base, medicamento registrado é 60% (art. 133,
  cClassTrib 200032); 200009/200010 não têm vínculo por NCM. O Anexo XIV
  foi revogado e não ressuscita aqui.
- **Descrição e condição decidem:** mesma NCM pode ter tratamentos
  diferentes (ex.: 9619.00.00 fralda × absorvente). Sem a sua confirmação,
  nenhum número único é fechado. Capítulo ou posição sozinhos não decidem
  redução — é a NCM de 8 dígitos.
- **Bases preliminares e não vinculantes:** a Calculadora da RFB é MIT
  **sem efeito vinculante ou normativo**; o Anexo VIII é preliminar e
  orientativo. Confira sempre a fonte oficial vigente antes de emitir.
- Não calcula imposto, não emite nota, não valida XML e não guarda dado
  nenhum. É base + consulta local, não produto nem serviço.

## Fundamento, fontes, versão e hash

| Base | Versão | SHA-256 |
| --- | --- | --- |
| cClassTrib IT 2025.002 | v1.71 (30/10/2026) | `fa3a5b6da965b93103e9e1b1f45920fcfee37e2735f3a74a25a666a8654ea719` |
| NCM × LC 214 | 2026.12.22 | `2cb9746d15640aef731b6d1ee6ed110f8cb496645997d7fdf70988ca2ae246b6` |
| Anexo VIII oficial (.xlsx, não distribuído) | v1.02.00 (26/10/2026) | `12cc80bc92687856b47e961b98cdbaa3f8cae568c099b3ef71994e73482ac7d0` |

Fontes (detalhe completo no manifesto e no `NOTICE`):

- **LC 214/2025 compilada** (com LC 227/2026): anexos de bens e
  arts. 125–149; Anexo XIV revogado. Consultada em 22/12/2026.
- **Calculadora de Tributos da RFB** (regime regular), v1.7.3
  (CHANGELOG de 26/11/2026), commit
  `0d4b073da96db8d015e50736d1552bbc7623224e`, MIT sem efeito vinculante:
  tabelas de anexo, NCM aplicável, exceção e classificação tributária
  após as 74 migrações Flyway (SHA-256 das migrações
  `57bba4a39c6248fe6096d8f5743bd75e81cc520911043ca56c82508222351fc3`).
  Aviso MIT integral no `NOTICE`.
- **Tabela cClassTrib/CST do Informe Técnico 2025.002 v1.71**
  (30/10/2026), via Calculadora e conferência cruzada com a consulta
  oficial do Portal DF-e SVRS (SHA-256 do snapshot
  `8a29c57ec36c988326464d7877510aae6787231657f5fc40485525025b8eb2e2`).
- **NCM vigente, Siscomex Classif** (JSON oficial), Resolução Gecex
  nº 948/2026, vigente em 22/12/2026, SHA-256 do arquivo
  `be8e62af360ca361b41b05d55337179327304868137d6ce19f3942ebb3bb9640`.
- **Anexo VIII — Tabela de Correlação LC 116 × NBS**, Portal da NFS-e,
  v1.02.00 (26/10/2026), CC BY-ND 3.0, preliminar e não vinculante.
  Página oficial:
  https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc/anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx

## Como rodar (um comando, sem rede)

Pré-requisito: Node 18 ou mais novo. Sem `npm install` (zero
dependência), sem conta, sem chave, sem rede:

```bash
node scripts/verificar-bases.mjs
```

Saída esperada: `Bases OK: cClassTrib 170 vigentes ... quarentena 2.`
Exit diferente de zero significa base reprovada — não use.

Consulta rápida no seu código:

```js
import { loadBases } from './src/bases.mjs';
const bases = loadBases();
console.log(bases.consultarNcm('10063021', { confirmadoItem: 'I-1' }).resultadoConfirmado);
// cClassTrib 200003 (cesta básica, alíquota zero), com fundamento e versão da base
console.log(bases.consultarNcm('96190000').perguntas);
// mesma NCM, descrição decide: fralda (Anexo VIII) ou absorvente (art. 147)?
```

## Casos-ouro: como os números são conferidos

```bash
node --test
```

A suíte (`test/bases.test.mjs`) roda sem rede e cobre: manifesto/hash e
contagens; cClassTrib proibidos que não existem no IT v1.71
(210001, 210002, 210003, 222002); os **25 casos-ouro NCM × LC 214**
(cesta básica e exceções, fralda × absorvente, dispositivo com comprador
comum × público/Cebas, medicamento nunca zero automático, Imposto
Seletivo e monofásico como camada separada, RTS/ZFM sem redução, Anexo
XIV revogado fora); e a integração de mercadoria (redução só confirmada;
código injetado e zero de medicamento rejeitados).

## Gerar as bases de novo (opcional)

Você não precisa gerar nada para usar o que está aqui. Para reproduzir
ou atualizar, baixe as fontes oficiais para fora do repositório e rode
os geradores. Divergência estrutural aborta (exit ≠ 0) em vez de gerar
base errada com cara de certa.

**Correlação LC 116 × NBS (Anexo VIII, CC BY-ND 3.0 — gere só para uso
próprio, não redistribua o derivado):**

```bash
# 1. Baixe o .xlsx oficial da página do Portal da NFS-e (link acima) e confira o hash:
sha256sum anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx
#    esperado: 12cc80bc92687856b47e961b98cdbaa3f8cae568c099b3ef71994e73482ac7d0
# 2. Gere localmente (requer: pip install openpyxl):
python3 scripts/gerar-base-servicos.py \
  --anexo-viii /caminho/anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx \
  --saida data/correlacao_lc116_nbs.json
```

Sem os joins opcionais (`--cclasstrib`/`--svrs-html` com o snapshot da
consulta SVRS e `--anexo-b` com o `.xlsx` oficial do Anexo B), redução,
fundamento e cTribNac saem `null` — percentual nunca é estimado. Na
geração de referência (com os dois joins): 997 pares item × NBS, 209
itens, 731 NBS distintas. O arquivo gerado está no `.gitignore`: não
versione nem redistribua (CC BY-ND 3.0, ver `NOTICE` seção 5).

**NCM × LC 214 e cClassTrib:**

```bash
python3 scripts/gerar-bases-ncm.py \
  --calculadora /caminho/calculadora-rtc-regime-regular \
  --calculadora-commit 0d4b073da96db8d015e50736d1552bbc7623224e \
  --ncm-vigente /caminho/ncm-vigente-siscomex.json \
  --data 2026-12-22
node scripts/verificar-bases.mjs
node --test
```

O clone da Calculadora é o repositório oficial da RFB
(https://github.com/ReceitaFederal/calculadora-rtc-regime-regular); o
estado válido é o banco após **todas** as migrações Flyway (a semente
inicial ainda traz o Anexo XIV revogado). A NCM vigente é o JSON oficial
do Siscomex Classif. Se a correlação gerada localmente existir em
`data/correlacao_lc116_nbs.json`, ela entra como conferência cruzada e
nome longo do IT; sem ela, a geração segue e `nome_it` sai `null`.
Atualizar versão de base exige revisão fiscal humana antes de usar:
hash novo, contagens e casos-ouro conferidos, divergência declarada.

## Estado do projeto e manutenção

Versão entregue em 22/12/2026, como está. Manutenção **por hobby, sem
suporte**: sem prazo de resposta, sem compromisso de atualização e sem
hospedagem. Fork é bem-vindo — é para isso que a licença é permissiva.
Quem precisar de garantia, prazo ou parecer, contrate um profissional.

## Licença e atribuições

Código próprio sob MIT (`LICENSE`); curadoria própria sob CC BY 4.0;
dados oficiais e Calculadora da RFB (MIT, aviso integral) e Anexo VIII
(CC BY-ND 3.0, derivado não distribuído) com carve-outs explícitos no
[`NOTICE`](NOTICE). Leia o `NOTICE` antes de reusar ou redistribuir.

## Autor

Samuel Marques Pinheiro da Silva, auditor fiscal.
Ferramenta educacional gratuita, feita para ajudar brasileiros a se prepararem para a Reforma Tributária.
Sem vínculo com a Receita Federal, com o Portal da NFS-e ou com qualquer órgão citado nas fontes.
