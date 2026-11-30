# Farol Normativo · Relatório da Rodada 6 — Boletins de Serviço

Data: 30/11/2026. Fonte: Boletins de Serviço da UFPB publicados no portal público do SIPAC (https://sipac.ufpb.br/public/visualizaBoletins.do?aba=p-boletins&publico=true), com os PDFs servidos pelo sig-arq. Originais em `Documents\Claude\01 Direção CT\Oraculovski\originais_boletins`, com SHA-256 em `base/boletins/inventario_boletins.csv` e, para cada ato incorporado, em `base/manifesto_originais.tsv`. Scripts em `scripts/r6/`.

## Resumo

| | Antes (Rodada 5) | Depois (Rodada 6) |
|---|---|---|
| Normas na base | 7.772 | 7.867 |
| Normas com texto integral | 3.728 | **3.811** (+83) |
| — de unidades, pró-reitorias e Reitoria (N9 e N10) | 8 | **86** |
| Relações | 30.203 | 30.670 (+467) |
| Relações estruturais (altera, revoga, regulamenta…) | 5.614 | 5.643 |
| Fila de coleta (sem texto, no escopo D104) | 613 | 635 |

**Leitura dos números.** O Boletim de Serviço é, na prática, a única fonte oficial on-line das portarias e instruções normativas da Reitoria e das pró-reitorias publicadas desde 2016: antes desta rodada o acervo tinha só 8 atos desse nível com texto. A maior parte do boletim, porém, é ato de pessoal (cerca de 31 mil dos 32 mil atos lidos), que não é norma e não entrou na base (D110). O aumento da fila (+22) vem, quase todo, de atos federais de pessoal citados pelas portarias (instruções normativas do SIPEC, portarias do Ministério da Economia) e portarias da Reitoria revogadas que não estavam nos boletins baixados.

## 1. Coleta

- **Inventário completo**: 702 boletins, de 1/2014 (22/01/2014) a 49/2026 (23/11/2026), com número, data e endereço no SIPAC (`base/boletins/inventario_boletins.csv`). Para 621 deles foi registrado também o endereço direto do PDF no sig-arq.
- **Baixados nesta rodada: 405 boletins** (1,8 GB), quase todos de 2016 a 2022, mais 6 edições antigas com nome no formato do SIPAC (`legado_BS_<n><ano>.pdf`).
- **Pendentes: 297 boletins** — cerca de 220 de 2023 a 2026 (o Chrome bloqueou os downloads automáticos do sig-arq até a liberação do site, e a retomada foi barrada pela proteção de permissões da sessão) e cerca de 75 de 2014 a 2018, que o SIPAC entrega como download direto. Os endereços estão no inventário; a coleta continua na próxima rodada.
- **Texto**: camada de texto dos PDFs (pdftotext). Só 2 edições têm menos de 2 mil caracteres (BS 8/2017 e 6/2017) e ficam para OCR.

## 2. Separação dos atos e seleção

`divide.py` separa cada edição em atos pelo cabeçalho (PORTARIA, RESOLUÇÃO, INSTRUÇÃO NORMATIVA, ORDEM DE SERVIÇO, EDITAL, ATO, DECISÃO com número), descartando o cabeçalho e o rodapé das páginas e as linhas de preâmbulo que só citam outra norma. Resultado: **32.304 atos**, assim classificados:

| Classe | Atos |
|---|---|
| Pessoal (designação, dispensa, progressão, férias, PAD, comissões…) | 31.327 |
| Administrativo (retificação, credenciamento, delegação para assinar termo…) | 354 |
| Resoluções dos conselhos superiores | 281 |
| Normativo (portaria ou instrução normativa com regra geral) | 173 |
| Editais | 122 |
| Outras resoluções (conselhos de centro, departamentos, colegiados, PPGs) | 47 |

`r6_ids.py` atribui órgão, número, ano e ID a cada candidato (o órgão das resoluções vem da cláusula "O CONSELHO…, no uso de suas atribuições"; o das portarias, da sigla do cabeçalho ou da assinatura). `r6_seleciona.py` decide pelo dispositivo principal (art. 1º, ou art. 2º quando o 1º só revoga): entram os atos que estabelecem normas, critérios ou procedimentos, disciplinam, regulamentam, delegam ou subdelegam competência, instituem política, programa ou auxílio; ficam fora designações, comissões, prorrogações, retificações de ato de pessoal e equivalências de componentes curriculares. A revisão manual (`r6_ajustes.json`) acrescentou 10 atos, excluiu 1 (recorte que só trouxe o bloco de assinatura do SIPAC), resolveu 15 casos sem órgão ou número e corrigiu o ano de 1 ID. Decisão de cada candidato em `scripts/r6/decisoes_r6.tsv`.

## 3. O que entrou na base

- **72 normas novas**: 59 portarias e instruções normativas (N10), 13 resoluções de conselho de centro, departamento, colegiado de curso e PPG (N9) e 2 resoluções do CONSUNI ausentes do SIGRH (20/2018 e 21/2018, D107). Destaques: medidas de enfrentamento da covid-19 (Portarias GR 90, 120, 154, 231 e 323/2020 e a cadeia de retorno ao trabalho presencial de 2021–2022), jornada de trabalho e controle de frequência dos técnico-administrativos (Portarias GR 164 e 165/2019), delegações de competência ao Pró-Reitor de Gestão de Pessoas (GR 230, 235 e 236/2019), heteroidentificação (IN 02/2020), diárias e passagens (IN 01/2020), colação de grau (IN PRG 03/2021, 01, 02 e 07/2022), fiscalização de contratos (GR 640/2021), comunicação institucional (IN conjunta ASCOM/SCS 02/2023).
- **6 normas da fila** ganharam texto: Portarias GR 154/2020, 164/2019, 244/2022 e 323/2020 e Portarias PRPG 46/2017 e 65/2020.
- **3 resoluções do CONSEPE com arquivo ruim no SIGRH** passaram a ter texto pelo boletim: 18/2019 e 15/2021 (arquivo sem texto) e 01/2021 (arquivo com outra norma) — D105.
- **303 resoluções do CONSUNI e do CONSEPE** que já tinham texto foram conferidas com a publicação no boletim: o art. 1º coincide. A segunda publicação ficou anotada no campo `obs`. Em 4 casos o boletim traz, com o mesmo número, ato de outro assunto (D106); nada foi alterado.

## 4. Relações

- **467 relações novas** (247 REMETE A, 191 FUNDAMENTA-SE EM, 21 REVOGA total, 8 ALTERA), tiradas pelo extrator das rodadas anteriores (`scripts/extrator.py`) e por uma extração complementar de revogação, retificação e alteração entre atos de unidade (D109).
- **17 normas marcadas revogadas** pelos atos da rodada, entre elas a cadeia das medidas da covid-19 (GR 90 → 120 → 154 → 231 → 323/2020, esta revogada pela GR 243/2022), as regras de horário do prédio da Reitoria (GR 2238/2016 → 39/2017 → 137/2017 e 223/2019) e as instruções normativas de colação de grau da PRG.
- **90 citações reidentificadas** (D108 e padrão D91 das instruções normativas federais: `BR-SGP-IN-19-2020`, `BR-SGP-IN-90-2021` etc.); 29 autocitações do cabeçalho descartadas.

## 5. Conferência por amostra

Amostra aleatória de 20 das 83 normas com texto do boletim: número e ano do ID conferem com o cabeçalho do ato em todas; a data do ato nunca é posterior à da edição do boletim. Varredura do fecho ("entra em vigor", "publique-se"): 4 atos sem a fórmula; 3 terminam com local, data e assinatura (estão completos) e 1 — **Portaria GR 165/2019** — está incompleto porque a camada de texto do PDF do BS 23/2019 termina no art. 3º. O aviso foi registrado na ficha e no texto.

## 6. Fila e próximos passos

- Baixar os 297 boletins pendentes (2014–2018 e 2023–2026) e rodar os mesmos scripts; os de 2023–2026 devem trazer as normas mais recentes da Reitoria e das pró-reitorias.
- OCR das 2 edições sem camada de texto (BS 8/2017 e 6/2017).
- Levar à SODS, junto com o pedido das resoluções não localizadas, as 4 divergências de numeração (D106) e a ausência das Res. CONSUNI 20 e 21/2018 no SIGRH (D107).
- Índice completo dos 32 mil atos (inclusive os de pessoal) está no acervo local (`_texto_boletins` e `atos.jsonl`), fora do repositório, para consulta interna.

> O Farol orienta e não decide: não substitui parecer da Procuradoria Federal junto à UFPB nem a deliberação dos conselhos.
