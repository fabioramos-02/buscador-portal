# Como o buscador do portal novo funciona

Task [#1384471](https://tfs.sgi.ms.gov.br/tfs/Global/XVIA/_workitems/edit/1384471). Fonte: extensão
`x-via-cms/extensions/directus-extension-portal-search/src/index.ts` e `x-via-cms/docs/BUSCA_DE_SERVICOS.md`
(clone em `D:\SETDIG\2026\Projetos\xvia-gitlab`, commit de 24/11/2026).

## Em linguagem simples

1. **Limpa o que você digitou.** Tira acento e letra maiúscula e descarta palavras que não dizem nada ("de", "para",
   "como", "quero", "preciso"). Se só sobrar isso, não mostra nada.
2. **Procura cada palavra, mesmo pela metade.** "licen" já acha "licenciamento". Entende o português: "consultar" e
   "consulta" contam como a mesma palavra.
3. **Aceita erro de digitação.** Compara pedaços de três letras. "bolitim" fica parecido com "boletim" e entra.
4. **Dá nota a cada serviço e ordena da maior para a menor:**
   - acertou no **nome** do serviço ou nas **palavras-chave** da carta: vale mais;
   - acertou em "Quem pode utilizar": vale médio;
   - acertou só na descrição: vale menos;
   - o nome ou a palavra-chave começa com o que você digitou: ganha um bônus.
5. Só mostra serviço publicado.

## O que casa e o que não casa (teste de 30/11/2026)

| Busca | Resultado | Por quê |
|---|---|---|
| "bolitim de ocorrencia" | 1º: Registrar boletim de ocorrências on-line | tolera erro de digitação |
| "pagar licenciamento" | 3º: Emitir guia de licenciamento anual | procura palavra por palavra |
| "de" | nada | palavra sem sentido é descartada |
| "ipva" | a consulta de débito não aparece entre os 10 primeiros | todos os serviços de IPVA têm "IPVA" no nome; a nota não sabe qual é o mais procurado e põe na frente quem repete a palavra |
| "rg" | a carteira de identidade não aparece | a carta tem "fazer RG" no nome popular, e o nome popular não entra na busca |
| "carnaval" | traz "Carteira de Visitante" e "cavalete" | a tolerância a erro aceita palavra que só começa com as mesmas letras e procura também na descrição (correção no furo 3 da página) |

## O que o editor da carta controla

O campo **Palavras-chave (busca)** da aba Geral é o de maior peso. Sigla, apelido e erro comum que estiverem ali
passam a achar o serviço na hora (o cache dura 30 segundos).
