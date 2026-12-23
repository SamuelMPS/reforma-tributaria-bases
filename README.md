# reforma-tributaria-bases

Tabelas da Reforma Tributária do consumo em JSON, com versão, fonte e
hash: vínculo NCM × anexos da LC 214/2025 e tabela cClassTrib do
Informe Técnico 2025.002. Inclui os geradores que produzem as bases a
partir das fontes oficiais, um verificador e testes com casos
conferidos um a um. Roda na sua máquina, sem conta e sem rede.

> **Não é parecer fiscal.** É material de estudo e apoio. Não substitui
> contador nem a legislação vigente. As bases são preliminares e não
> vinculantes, nas versões declaradas abaixo. Sem garantia (ver
> `LICENSE` e `NOTICE`).

## O problema

Com o IBS/CBS, o documento fiscal passa a usar códigos novos (CST,
cClassTrib, NBS, cIndOp) e a redução de alíquota depende de listas em
anexos da LC 214/2025. Essas tabelas têm versão, mudam com frequência
e, em vários casos, o código sozinho não decide o tratamento: a
descrição do produto e as condições da operação decidem. Este
repositório guarda as tabelas com a proveniência registrada, declara
onde elas não decidem e permite conferir os números.

## O que tem aqui

- **NCM × LC 214** (`data/bases/ncm-lc214.v2026.12.22.json`): 412 itens
  dos anexos I, IV, V, VI, VII, VIII, IX, X, XI, XII, XIII e XV (itens
  de bens e de serviços; item de serviço não tem vínculo NCM), 906
  vínculos de prefixo de NCM com exceções, 444 prefixos distintos, 72
  exceções, 23 prefixos de Imposto Seletivo como alerta e a descrição
  das 10.516 NCM de 8 dígitos vigentes. A consulta fica em
  `src/bases.mjs` (`consultarNcm`, `buscarNcm`, `resolverMercadoria`).
  Redução só sai com descrição e condições confirmadas por quem chama;
  percentual nenhum é presumido.
- **cClassTrib IT 2025.002 v1.71**
  (`data/bases/cclasstrib-it-2025.002-v1.71.json`): 173 códigos, 170
  vigentes, 18 CST, com redução de IBS/CBS e fundamento por código.
- **Curadoria própria** (`data/bases/curadoria-ncm.json`): condições
  por anexo, perguntas que resolvem o enquadramento e regras sem anexo
  (arts. 133, 146, 147 e 149). Fica separada dos dados oficiais e tem
  hash no manifesto.
- **Manifesto** (`data/bases/manifesto-bases.json`): fonte, versão,
  hash e contagens de cada base, mais os alertas de divergência e a
  quarentena descritos abaixo.
- **Geradores** (`scripts/gerar-bases-ncm.py`,
  `scripts/gerar-base-servicos.py`), **verificador**
  (`scripts/verificar-bases.mjs`) e **testes** (`test/bases.test.mjs`).
- **Correlação LC 116 × NBS (Anexo VIII)**: só o gerador e as
  instruções para gerar na sua máquina. O JSON derivado não é
  distribuído aqui, por licença (ver Limites e `NOTICE`, seção 5).

## O que não faz — limites

- Não calcula imposto, não emite nota, não valida XML e não guarda
  dado nenhum. É base de dados com consulta local.
- **Quarentena de 2 vínculos.** Na Calculadora da RFB, as NCM
  2303.20.00 e 2303.30.00 (resíduos agroindustriais) estão ligadas ao
  item 11 do Anexo X, que é cessão temporária de direitos de autor de
  obras jornalísticas, com cClassTrib 200038, do Anexo IX. O vínculo
  não se sustenta e foi excluído da base; ele fica registrado na
  quarentena do manifesto. Não há perda de cobertura: o prefixo 2303
  já está vinculado aos itens IX-7 e IX-20, então as duas NCM seguem
  casando no Anexo IX, com descrição e destinação decidindo entre os
  itens. Se uma versão futura da Calculadora corrigir o vínculo, as
  contagens mudam e os testes falham até alguém revisar.
- **Divergências de contagem entre a lei e a Calculadora.** Os itens
  vêm da tabela da Calculadora; as contagens da lei foram conferidas
  no texto compilado da LC 214/2025 em 22/12/2026. Item ausente na
  fonte não foi completado por inferência:

  | Anexo | Lei compilada | Calculadora | Diferença |
  | --- | --- | --- | --- |
  | V | 26 subitens | 24 | Faltam os subitens de bens 1.10 e 2.10, sem texto nem vínculo nesta base. Produto desses subitens não casa por aqui. |
  | IX | 35 itens | 34 | Falta o item 34, de serviço. Sem efeito em vínculo NCM. |
  | X | 57 itens | 51 | Faltam os itens 49 a 54. Os itens de bens presentes (42 a 45) têm vínculo; o resto do anexo é serviço e direitos, sem NCM nesta base. |
  | XI | 44 subitens | 35 | Faltam os subitens de serviço 1.4 a 1.12. Os 30 subitens de bens estão presentes. |
  | XII | 17 itens | 19 linhas | Só subdivisão: o item 1 aparece como 1.1 a 1.3. |
  | XIII | 6 itens | 7 linhas | Só subdivisão: o item 2 aparece como 2.1 e 2.2. |

  Os mesmos alertas estão no manifesto, e o verificador reprova a
  base se eles sumirem.
- **Casos que o código não decide:** Imposto Seletivo (entra só como
  alerta de prefixo, sem alíquota), Zona Franca de Manaus e Áreas de
  Livre Comércio, regime monofásico de combustíveis, remessa pelo RTS,
  importação com regime aduaneiro especial e automóvel para pessoa
  com deficiência ou taxista (arts. 149 a 156). A consulta devolve
  alerta e "não decidível", não um resultado fechado.
- **Medicamento com alíquota zero nunca é automático.** O zero do
  art. 146 depende de linha de cuidado, registro sanitário e da lista
  do ato conjunto MF/CGIBS, divulgada a cada 120 dias e não localizada
  em fonte primária em 22/12/2026. Nesta base, medicamento registrado
  fica em 60% (art. 133, cClassTrib 200032); os códigos 200009 e
  200010 não têm vínculo por NCM. O Anexo XIV foi revogado pela
  LC 227/2026 e não aparece aqui.
- **A mesma NCM pode ter tratamentos diferentes.** Exemplo: 9619.00.00
  é fralda (Anexo VIII, 60%) ou absorvente e coletor menstrual
  (art. 147, alíquota zero). Sem a confirmação da descrição e das
  condições, a consulta não fecha número nenhum. Capítulo ou posição
  sozinhos também não decidem: é preciso a NCM de 8 dígitos.
- **As fontes são preliminares e não vinculantes.** A Calculadora da
  RFB é código aberto sob MIT, sem efeito vinculante ou normativo. O
  Anexo VIII é material preliminar e orientativo do Portal da NFS-e.
  Confira a fonte oficial vigente antes de emitir qualquer documento.

## Fontes, versões e hashes

| Base | Versão | SHA-256 |
| --- | --- | --- |
| cClassTrib IT 2025.002 | v1.71 (30/10/2026) | `fa3a5b6da965b93103e9e1b1f45920fcfee37e2735f3a74a25a666a8654ea719` |
| NCM × LC 214 | 2026.12.22 | `3b3b8bd548cac3fe191a1c6e653b2d18278e3d1862e789b56caba0b244860351` |
| Curadoria própria | revisada em 22/12/2026 | `97ea9bfbf83fca8a352fd7cf81179fa0c2889768d761e3275ed41ecd6b0f058f` |
| Anexo VIII oficial (.xlsx, não distribuído) | v1.02.00 (26/10/2026) | `12cc80bc92687856b47e961b98cdbaa3f8cae568c099b3ef71994e73482ac7d0` |

De onde veio cada base (detalhe completo no manifesto e no `NOTICE`):

- **LC 214/2025 compilada**, já com a LC 227/2026: anexos de bens e
  arts. 125 a 149; Anexo XIV revogado. Consultada em 22/12/2026.
- **Calculadora de Tributos da RFB** (regime regular), v1.7.3, commit
  `0d4b073da96db8d015e50736d1552bbc7623224e`, MIT sem efeito
  vinculante. Os vínculos saem das tabelas de anexo, NCM aplicável,
  exceção e classificação tributária depois das 74 migrações Flyway
  (SHA-256 das migrações:
  `57bba4a39c6248fe6096d8f5743bd75e81cc520911043ca56c82508222351fc3`).
  Repositório oficial:
  https://github.com/ReceitaFederal/calculadora-rtc-regime-regular
- **Tabela cClassTrib/CST do Informe Técnico 2025.002 v1.71**
  (30/10/2026), pela Calculadora, com conferência cruzada na consulta
  oficial do Portal DF-e SVRS (SHA-256 do snapshot:
  `8a29c57ec36c988326464d7877510aae6787231657f5fc40485525025b8eb2e2`).
  O nome longo de 32 códigos vem desse snapshot.
- **NCM vigente do Siscomex Classif** (JSON oficial), Resolução Gecex
  nº 948/2026, vigente em 22/12/2026 (SHA-256 do arquivo:
  `be8e62af360ca361b41b05d55337179327304868137d6ce19f3942ebb3bb9640`).
- **Anexo VIII — Tabela de Correlação LC 116 × NBS**, Portal da NFS-e,
  v1.02.00 (26/10/2026), CC BY-ND 3.0, preliminar e não vinculante:
  https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc/anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx

## Como rodar

Pré-requisito: Node 18 ou mais novo. Não há dependência para instalar
(`package.json` sem dependências), nem conta, chave ou rede:

```bash
node scripts/verificar-bases.mjs
```

Saída esperada, em uma linha: `Bases OK: cClassTrib 170 vigentes ...
quarentena 2.` Código de saída diferente de zero quer dizer base
reprovada. Não use.

Consulta no seu código:

```js
import { loadBases } from './src/bases.mjs';
const bases = loadBases();
console.log(bases.consultarNcm('10063021', { confirmadoItem: 'I-1' }).resultadoConfirmado);
// cClassTrib 200003 (cesta básica, alíquota zero), com fundamento e versão da base
console.log(bases.consultarNcm('96190000').perguntas);
// mesma NCM, a descrição decide: fralda (Anexo VIII) ou absorvente (art. 147)?
```

## Testes

```bash
node --test test/bases.test.mjs
```

A suíte roda sem rede e cobre: hashes e contagens do manifesto
conferidos contra os dados; códigos que não existem no IT v1.71
(210001, 210002, 210003, 222002); os 25 casos conferidos de NCM ×
LC 214 (cesta básica e exceções, fralda × absorvente, dispositivo com
comprador comum × público/Cebas, medicamento nunca zero automático,
Imposto Seletivo e monofásico como camada separada, RTS e ZFM sem
redução, Anexo XIV fora); a quarentena das NCM 2303.20.00 e
2303.30.00; as divergências declaradas; e a integração de mercadoria
(redução só com confirmação; código injetado e zero de medicamento
rejeitados). As contagens estão fixas nos testes de propósito: se uma
fonte nova mudar os números, o teste falha e a atualização passa por
revisão humana antes de qualquer uso.

## Gerar as bases de novo (opcional)

Para usar o que está aqui, não precisa gerar nada. Para reproduzir ou
atualizar, baixe as fontes oficiais para fora do repositório e rode os
geradores. Divergência estrutural interrompe a geração com erro, em
vez de produzir base errada.

**Correlação LC 116 × NBS (Anexo VIII).** A fonte é CC BY-ND 3.0:
gere só para uso próprio e não redistribua o arquivo gerado.

```bash
# 1. Baixe o .xlsx oficial (link em Fontes) e confira o hash:
sha256sum anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx
#    esperado: 12cc80bc92687856b47e961b98cdbaa3f8cae568c099b3ef71994e73482ac7d0
# 2. Gere localmente. Requer Python 3 e openpyxl (pip install openpyxl):
python3 scripts/gerar-base-servicos.py \
  --anexo-viii /caminho/anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx \
  --saida data/correlacao_lc116_nbs.json
```

A saída traz os pares item × NBS, o item sem NBS na fonte (99.01.01) e
a regra de substituição de cIndOp da planilha. Sem os joins opcionais
(`--cclasstrib` ou `--svrs-html` com o snapshot da consulta SVRS, e
`--anexo-b` com o `.xlsx` oficial do Anexo B), redução, fundamento e
cTribNac saem `null`: percentual não é estimado. Na geração de
referência, com os dois joins, são 997 pares item × NBS, 209 itens e
731 NBS distintas; os joins não mudam essas contagens, só preenchem
os campos. O arquivo gerado está no `.gitignore`. Não versione nem
redistribua.

**NCM × LC 214 e cClassTrib:**

```bash
python3 scripts/gerar-bases-ncm.py \
  --calculadora /caminho/calculadora-rtc-regime-regular \
  --calculadora-commit 0d4b073da96db8d015e50736d1552bbc7623224e \
  --ncm-vigente /caminho/ncm-vigente-siscomex.json \
  --data 2026-12-22
node scripts/verificar-bases.mjs
node --test test/bases.test.mjs
```

O clone da Calculadora é o repositório oficial da RFB (link em
Fontes). O estado válido é o banco depois de todas as migrações
Flyway; a semente inicial ainda traz o Anexo XIV revogado. A NCM
vigente é o JSON oficial do Siscomex Classif. Só biblioteca padrão do
Python.

Um aviso sobre reprodução: os hashes da tabela acima só se repetem se
a correlação gerada localmente, com o join SVRS, estiver em
`data/correlacao_lc116_nbs.json` (ou for passada com `--correlacao`).
Sem ela, a geração termina e o verificador aprova, mas o nome longo
do IT sai `null` nos 32 códigos e os hashes das duas bases mudam. O
gerador avisa isso na tela.

Atualizar a versão de uma base exige revisão fiscal humana: hash novo,
contagens e casos conferidos, divergência declarada no manifesto e
neste README.

## Manutenção

Versão de 22/12/2026, entregue como está. Manutenção por hobby, sem
suporte: sem prazo de resposta, sem compromisso de atualização e sem
hospedagem. Quem precisar de garantia, prazo ou parecer deve contratar
um profissional. Correção de erro com fonte oficial é bem-vinda; o
resto, sem promessa.

## Licença

Código próprio (`src/`, `scripts/`, `test/`) sob MIT, no arquivo
`LICENSE` — é a licença declarada no `package.json`. Curadoria própria
sob CC BY 4.0. Dados oficiais, tabelas da Calculadora da RFB (MIT, com
o aviso integral reproduzido) e Anexo VIII (CC BY-ND 3.0, derivado não
distribuído) têm ressalvas próprias no [`NOTICE`](NOTICE). Leia o
`NOTICE` antes de reusar ou redistribuir qualquer parte.

## Autor

Samuel Marques Pinheiro da Silva, auditor fiscal.
Material educacional gratuito, para quem está se preparando para a
Reforma Tributária. Sem vínculo com a Receita Federal, com o Portal da
NFS-e ou com qualquer órgão citado nas fontes.
