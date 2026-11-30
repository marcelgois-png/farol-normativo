# Farol Normativo · Relatório da Rodada 6 — Boletins de Serviço

Data: 30/11/2026. Fonte: Boletins de Serviço da UFPB publicados no portal público do SIPAC (https://sipac.ufpb.br/public/visualizaBoletins.do?aba=p-boletins&publico=true), com os PDFs servidos pelo sig-arq. Originais em `Documents\Claude\01 Direção CT\Oraculovski\originais_boletins`, com SHA-256 em `base/boletins/inventario_boletins.csv` e, para cada ato incorporado, em `base/manifesto_originais.tsv`. Scripts em `scripts/r6/`.

## Resumo

| | Antes (Rodada 5) | Depois (Rodada 6) |
|---|---|---|
| Normas na base | 7.772 | 7.979 |
| Normas com texto integral | 3.728 | **3.891** (+163) |
| — de unidades, pró-reitorias e Reitoria (N9 e N10) | 8 | **157** |
| Relações | 30.203 | 30.999 (+796) |
| Relações estruturais (altera, revoga, regulamenta…) | 5.614 | 5.680 |
| Fila de coleta (sem texto, no escopo D104) | 613 | 671 |

**Leitura dos números.** O Boletim de Serviço é, na prática, a única fonte oficial on-line das portarias e instruções normativas da Reitoria e das pró-reitorias: antes desta rodada o acervo tinha só 8 atos desse nível com texto; agora tem 157. A maior parte do boletim, porém, é ato de pessoal (cerca de 42 mil dos 43,8 mil atos lidos), que não é norma e não entrou na base (D110). O aumento da fila (+58) vem, quase todo, de atos federais citados pelas portarias (decretos e instruções normativas de pessoal e de contratações, portarias do Ministério da Economia e da CGU) e de portarias de unidades revogadas ou citadas que não foram publicadas nos boletins.

## 1. Coleta

- **Inventário completo e coleta completa**: 702 boletins, de 1/2014 (22/01/2014) a 49/2026 (23/11/2026), todos baixados e com texto extraído (`base/boletins/inventario_boletins.csv`, com o endereço no SIPAC, o endereço direto no sig-arq quando houver e o SHA-256 de cada PDF).
- Os boletins de 2014 a 2018 chegam do SIPAC como download direto com nome sem extensão (`BS_<n><ano>`); foram guardados como `legado_BS_<n><ano>.pdf`. Os demais, como `bs_<idBoletim>__BS_<n>-<ano>.pdf`. Os BS 10/2016 e 43/2018 foram baixados manualmente pela coordenação.
- **Texto**: camada de texto dos PDFs (pdftotext). Duas edições têm menos de 2 mil caracteres (BS 8/2017 e 6/2017) e ficam para OCR.

## 2. Separação dos atos e seleção

`divide.py` separa cada edição em atos pelo cabeçalho (PORTARIA, RESOLUÇÃO, INSTRUÇÃO NORMATIVA, ORDEM DE SERVIÇO, EDITAL, ATO, DECISÃO com número), descartando cabeçalho e rodapé das páginas e as linhas de preâmbulo que só citam outra norma. Resultado: **43.807 atos**:

| Classe | Atos |
|---|---|
| Pessoal (designação, dispensa, progressão, férias, PAD, comissões…) | 41.786 |
| Administrativo (retificação, credenciamento, delegação para assinar termo…) | 733 |
| Normativo (portaria ou instrução normativa com regra geral) — candidato | 531 |
| Resoluções dos conselhos superiores | 489 |
| Editais | 198 |
| Outras resoluções (conselhos de centro, departamentos, colegiados, PPGs) | 70 |

`r6_ids.py` atribui órgão, número, ano e ID (órgão das resoluções pela cláusula "O CONSELHO…, no uso de suas atribuições"; das portarias pela sigla do cabeçalho ou pela assinatura). `r6_seleciona.py` decide pelo dispositivo principal (art. 1º, ou art. 2º quando o 1º só revoga) e pela ementa: entram os atos que estabelecem normas, critérios ou procedimentos, disciplinam, regulamentam, delegam ou subdelegam competência, instituem política, programa, auxílio ou comitê permanente; ficam fora designações, comissões, grupos de trabalho, equipes de planejamento de contratação, prorrogações, retificações de ato de pessoal e equivalências de componentes curriculares. A revisão manual (`r6_ajustes.json`) decidiu os 60 atos sem órgão ou número identificável (entre os excluídos, atos da Procuradoria Federal, minutas sem número e linhas de bibliografia), acrescentou 10 atos, retirou 5 (entre eles 2 recortes incompletos) e corrigiu 1 ID. Decisão de cada candidato em `scripts/r6/decisoes_r6.tsv`.

## 3. O que entrou na base

- **152 normas novas**: 113 portarias e instruções normativas (N10), 28 resoluções de conselho de centro, departamento, colegiado de curso, PPG e órgãos (N9) e 11 resoluções do CONSUNI que não estavam na base — 20 e 21/2018 (ausentes do SIGRH, D107) e 23 a 31/2026 (posteriores à última coleta do SIGRH: regimentos do CTDR e do CRAS, IPE-UFPB, dispositivos digitais nas escolas vinculadas, Política de Qualidade de Vida no Trabalho, escolha de diretores de Centro, cursos técnico em Enfermagem e de Educação Especial).
- Destaques entre as portarias: medidas da covid-19 (GR 90, 120, 154, 231 e 323/2020) e o retorno ao trabalho presencial (2021–2022); jornada e frequência dos técnico-administrativos (GR 164 e 165/2019, GR 60 e 31/2026, flexibilização da jornada); delegações de competência (GR 230, 235 e 236/2019; 31/2025; 94/2023; 536, 609 e 610/2016); heteroidentificação (IN 02/2020; GR 74/2023, 153 e 186/2024); política de comunicação (GR 102/2024); segurança da informação (GR 18/2024, 50/2025); Plano de Integridade (GR 284 e 285/2025) e Manual sobre Nepotismo (GR 207/2026); sigilo de documentos (GR 157/2025); fiscalização de contratos (GR 640/2021, PRA 91/2024); colação de grau e estágios (instruções normativas da PRG de 2021 a 2025); diárias e passagens (IN PRA 01/2014 e IN 01/2020); normas do CRAS (2025–2026).
- **8 normas da fila** ganharam texto: Portarias GR 154/2020, 164/2019, 21/2025, 244/2022, 31/2026 e 323/2020 e Portarias PRPG 46/2017 e 65/2020.
- **3 resoluções do CONSEPE com arquivo ruim no SIGRH** passaram a ter texto pelo boletim: 18/2019 e 15/2021 (sem texto) e 01/2021 (arquivo com outra norma) — D105.
- **497 resoluções do CONSUNI e do CONSEPE** que já tinham texto foram conferidas com a publicação no boletim (o art. 1º coincide); a segunda publicação ficou anotada no campo `obs`. Em 9 casos o boletim traz, com o mesmo número, ato de outro assunto (D106); nada foi alterado.

## 4. Relações

- **796 relações novas** (449 REMETE A, 281 FUNDAMENTA-SE EM, 42 REVOGA total, 2 REVOGA parcial, 21 ALTERA, 1 REGULAMENTA), tiradas pelo extrator das rodadas anteriores (`scripts/extrator.py`) e por uma extração complementar de revogação, retificação e alteração entre atos de unidade, inclusive listas ("Ficam revogadas a IN 04/2022 e a IN 07/2022") (D109).
- **26 normas marcadas revogadas** pelos atos da rodada, entre elas a cadeia das medidas da covid-19 (GR 90 → 120 → 154 → 231 → 323/2020, esta revogada pela GR 243/2022), a do retorno presencial (GR 60/2021, revogada pela 124/2021; GR 125/2021 → 1061 → 1179/2021 → 244/2022), as regras de horário do prédio da Reitoria (GR 2238/2016 → 39/2017 → 137/2017 e 223/2019) e as instruções normativas de colação de grau da PRG (02 e 03/2021, 02, 04 e 07/2022, 01/2018).
- **162 citações reidentificadas** (D108 e padrão D91 das instruções normativas federais, ex.: `BR-SGP-IN-90-2021`, `BR-MGI-IN-23-2023`); 64 autocitações do cabeçalho descartadas; 1 revogação de anexo corrigida de total para parcial (Res. CCP 06/2017).

## 5. Conferência por amostra

Amostra aleatória de 25 das 163 normas com texto do boletim: número e ano do ID conferem com o cabeçalho do ato em todas; a data do ato nunca é posterior à da edição do boletim. Varredura do fecho ("entra em vigor", "publique-se", local e data, assinatura digital): só a **Portaria GR 165/2019** está incompleta, porque a camada de texto do PDF do BS 23/2019 termina no art. 3º; o aviso foi registrado na ficha e no texto. Varredura de textos curtos: 2 recortes incompletos (Res. LMCA 01/2023 e Res. CPT-CCTE 01/2025) foram retirados e ficam para nova leitura.

## 6. Fila e próximos passos

- OCR das 2 edições sem camada de texto (BS 8/2017 e 6/2017) e nova leitura dos 2 recortes incompletos.
- Levar à SODS, junto com o pedido das resoluções não localizadas, as 9 divergências de numeração (D106) e a ausência das Res. CONSUNI 20 e 21/2018 no SIGRH (D107).
- Atualizar o SIGRH das resoluções de 2026 (o boletim mostrou CONSUNI 23 a 31/2026, ainda fora da última coleta).
- Índice completo dos 43,8 mil atos (inclusive os de pessoal) está no acervo local (`originais_boletins\indice_atos_boletins.csv`), fora do repositório, para consulta interna.

> O Farol orienta e não decide: não substitui parecer da Procuradoria Federal junto à UFPB nem a deliberação dos conselhos.
