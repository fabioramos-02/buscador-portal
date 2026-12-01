# Novas ideias para o buscador, sem IA

Proposta de Antonio (SGD), 01/12/2026. São 8 ideias que não estão na aba "Evolução sem IA". Cada uma diz o
problema, como funciona, o dado da carta que usa, quem faz e como testar.

## Ordem sugerida

| Agora | Próximo | Depois |
|---|---|---|
| 3. Busca curta casa em campo forte | 1. Sigla do órgão | 7. Autocompletar |
| 2. Verbo e "2ª via" | 4. Sinônimos tirados das buscas | 8. Buscas populares |
| 6. Saúde da carta para a busca | 5. Fila de buscas que falharam | |

## Entender o que o cidadão digitou

### 1. Busca pela sigla do órgão

- **Problema:** quem digita "detran", "sefaz" ou "procon" quer o órgão ou os serviços dele. Hoje a sigla só conta
  se estiver no nome ou na palavra-chave da carta. O órgão em si não aparece.
- **Como funciona:** se a busca é igual à sigla ou ao nome de um órgão ativo, o resultado abre com um card do órgão
  (nome, telefone, ouvidoria, site) e, abaixo, os serviços dele. Sigla com outra palavra ("detran licenciamento")
  só filtra os serviços pelo órgão.
- **Dado:** `organizations.acronym`, `name`, `phone`, `ombudsman_url`, `website_url`, `status`.
- **Quem faz:** X-VIA (regra na busca e card na tela). SGD confere as siglas.
- **Testar:** `detran`, `sefaz`, `procon`, `detran licenciamento`. Acerto: card do órgão no topo.

### 2. Verbo e "2ª via" com o mesmo sentido

- **Problema:** o cidadão fala "tirar", "fazer", "2 via". A carta diz "Emitir", "Solicitar", "Segunda via".
  "2 via do rg" falha nos dois portais.
- **Como funciona:** antes de buscar, troca cada forma por uma só:
    - "2 via", "2a via", "2ª via", "2° via" e "segunda via" viram "segunda via";
    - "tirar", "fazer", "emitir", "solicitar", "pedir" e "requerer" contam como a mesma palavra;
    - "pagar", "boleto", "guia" e "débito" contam como a mesma palavra.

    O buscador já entende "consultar" e "consulta" como iguais. Esta lista cobre o que ele não sabe.
- **Dado:** só a lista, guardada junto com a de sinônimos.
- **Quem faz:** SGD escreve a lista (umas 20 linhas). X-VIA liga no mesmo dicionário dos sinônimos.
- **Testar:** `2 via do rg`, `2ª via cnh`, `tirar rg`, `pagar ipva`.

### 3. Busca curta precisa casar em campo forte

- **Problema:** "sao paulo" casa só na descrição de uma carta de frigorífico, e ela vem em 1º. O furo 3 não é só
  de tolerância a erro: um campo fraco ganha sozinho.
- **Como funciona:** busca com 1 ou 2 palavras só traz a carta se pelo menos uma palavra casar em campo forte
  (nome, nome popular, palavra-chave, sigla do órgão). Casar só na descrição ou em "Quem pode utilizar" passa a
  valer apenas em busca com 3 palavras ou mais. Se nada passar, a tela diz "nada encontrado".
- **Dado:** os mesmos pesos por campo que o buscador já usa.
- **Quem faz:** X-VIA (uma condição a mais antes de ordenar).
- **Testar:** `sao paulo`, `carnaval` e `aline` não trazem nada. `procon`, `itcd` e `cnh` continuam acertando.

### 4. Sinônimos tirados das próprias buscas

- **Problema:** a lista de sinônimos depende de alguém adivinhar o que o cidadão digita.
- **Como funciona:** todo mês, um script lê o Matomo e procura, na mesma visita, uma busca **sem clique** seguida,
  em até 2 minutos, de outra busca **com clique**. Exemplo: "indetidade", depois "identidade", depois abriu a
  carta. Os pares que se repetem em 3 visitas ou mais viram uma lista de candidatos: o termo do cidadão e a carta
  que ele abriu. A SGD aprova e põe o termo na palavra-chave da carta.
- **Dado:** visitas do Matomo, com as páginas em ordem (`Live.getLastVisitsDetails`).
- **Quem faz:** SGD (script em Python) e o órgão aprova. Nada muda no código da X-VIA.
- **Testar:** cada termo aprovado entra no `casos.json`, com a carta como resposta certa.

## Medir e cuidar da carta

### 5. Fila de buscas que falharam, no BI

- **Problema:** o BI da SETDIG mostra os termos mais buscados, mas não diz quais deram errado. A curadoria mensal
  não tem lista de trabalho.
- **Como funciona:** nova seção no BI: "Que buscas o cidadão fez e não achou?". Para cada termo: quantas buscas,
  quantas saíram sem abrir nenhum serviço e a carta provável (a mais aberta depois dessa busca). Em ordem de
  volume e falha.
- **Dado:** Matomo. No portal antigo, a página de busca, quem saiu dela e para onde foi. No portal novo, a X-VIA
  registra a busca no Matomo com o número de resultados. Aí o Matomo já mostra as buscas sem resultado.
- **Quem faz:** SGD (coleta e seção no BI). X-VIA só a linha de registro no portal novo.
- **Testar:** "rg", "indetidade" e "matrícula escolar" aparecem no topo da fila no período do teste.

### 6. Saúde da carta para a busca

- **Problema:** a palavra-chave é o campo que mais pesa na busca, mas ninguém sabe quantas cartas estão sem ela.
- **Como funciona:** relatório "Quais cartas o cidadão tem mais dificuldade de achar?": cartas ativas sem
  palavra-chave, sem nome popular ou com nome que não começa por verbo ("IPVA - redução…" em vez de "Pedir
  redução…"), em ordem de acesso. Com resumo por órgão ("SEFAZ: 40 de 120 cartas sem palavra-chave") para cobrar
  quem edita.
- **Dado:** `services` (`keywords`, `popular_name`, `name`, `organization_id`, `status`) e os acessos
  (`service_metrics.view_count` no portal novo; Matomo do antigo até lá).
- **Quem faz:** SGD (consulta ao CMS e página no BI ou planilha). O órgão corrige no CMS.
- **Testar:** a carta da carteira de identidade aparece na lista sem a palavra-chave "rg" antes da correção.

## Ajudar antes de buscar

### 7. Autocompletar

- **Problema:** muito erro vem da digitação ("bolitim", "licenciamnto").
- **Como funciona:** a partir da 3ª letra, até 6 sugestões: nomes de carta, nomes populares e siglas de órgão que
  começam com o que foi digitado, em ordem de acesso. Escolher a sugestão abre a carta direto. Funciona pelo
  teclado, e o leitor de tela anuncia quantas sugestões há.
- **Dado:** `services.name`, `popular_name`, `keywords`, `organizations.acronym`, `view_count`.
- **Quem faz:** X-VIA (caixa de busca do portal). Usar componente do Design System MS, se houver.
- **Testar:** digitar "bol", "lice" e "ipv" e conferir a 1ª sugestão.

### 8. Buscas populares abaixo da caixa vazia

- **Problema:** quem chega na busca sem saber o nome do serviço não tem por onde começar.
- **Como funciona:** ao clicar na caixa vazia, aparecem 6 a 8 atalhos ("IPVA", "CNH", "Boletim de ocorrência",
  "Inscrição estadual"), cada um ligado à carta certa. A lista vem das buscas do mês anterior, revista pela SGD
  para tirar termo sem sentido.
- **Dado:** termos mais buscados no Matomo (o BI da SETDIG já tem).
- **Quem faz:** SGD manda a lista. X-VIA põe na tela (lista simples no CMS, como a de serviços em destaque).
- **Testar:** cada atalho abre a carta prevista.
