"""Gera saida/<rodada>/buscador.html (resumo com os furos, busca por busca com vídeos, docs, roteiro e proposta) da rodada mais recente.

Uso: python pagina.py
"""
import html
import json
from collections import Counter
from pathlib import Path
from urllib.parse import quote

AQUI = Path(__file__).parent
ACERTO = {"1º lugar", "top 3", "certo"}
COR = {"1º lugar": "ok", "top 3": "ok", "certo": "ok", "até o 10º": "meio",
       "não achou": "ruim", "falso positivo": "ruim", "erro": "ruim"}
ROTEIRO = ["ipva", "rg", "pagar licenciamento", "bolitim de ocorrencia", "carteira de indentidade",
           "matrícula escolar", "certidão negativa", "comunicação de venda", "infracao", "carnaval"]

GRUPOS = {  # como explicar cada tipo de busca para quem não é técnico
    "frequente": ("Buscas mais feitas", "As palavras que o cidadão mais digitou no portal antigo."),
    "frase do cidadão": ("Frases do cidadão", "Do jeito que a pessoa fala: \"pagar licenciamento\", \"2 via do rg\"."),
    "erro de digitação": ("Com erro de digitação", "Buscas reais com letra trocada ou sem acento."),
    "não deveria trazer": ("Buscas sem sentido", "Aqui o certo é não trazer nenhum serviço."),
}

FUROS = [
    {"titulo": "\"ipva\" não traz a consulta de débito",
     "termos": ["ipva"],
     "o_que": "É a 2ª busca mais feita do portal. O novo acha 27 serviços de IPVA, e a consulta de débito e o boleto, "
              "que é o que a maioria quer, ficam fora dos 10 primeiros.",
     "correcao": "Desempatar pela métrica Visualizações da carta no CMS: o serviço mais aberto vem primeiro.",
     "quem": "X-VIA soma a métrica à nota da busca; SGD manda os acessos do Matomo para começar."},
    {"titulo": "\"rg\" não traz a carteira de identidade",
     "termos": ["rg", "2 via do rg"],
     "o_que": "A carta da carteira de identidade diz \"fazer RG\" no nome popular, mas o buscador novo não lê esse "
              "campo. Quem digita RG não acha o serviço.",
     "correcao": "Pôr o nome popular da carta na busca, com o mesmo peso do nome, e cadastrar o sinônimo RG = identidade = CIN.",
     "quem": "X-VIA (uma mudança no índice); SGD mantém a lista de sinônimos."},
    {"titulo": "Busca sem sentido traz serviço",
     "termos": ["carnaval", "aline", "sao paulo"],
     "o_que": "A tolerância a erro de digitação aceita palavra que só começa com as mesmas letras, e procura também "
              "na descrição. Em homologação (01/12/2026), \"paulo\" traz 369 serviços (qualquer palavra com \"pa\"), "
              "\"pizza\" traz 11 (\"piano\"), \"carnaval\" traz \"cavalete\" e \"aline\" traz \"alinhando\". "
              "O cidadão vê resultado errado em vez de \"nada encontrado\".",
     "correcao": "Aceitar erro de digitação só quando faltam poucas letras para a palavra do nome ou da palavra-chave: "
                 "1 letra trocada em palavra de 3 a 5 letras, 2 em palavra maior. Tirar a descrição da tolerância a "
                 "erro. Sigla de até 3 letras casa só a palavra inteira (\"rg\" deixa de casar \"RGPS\"). Nas buscas "
                 "do teste, \"bolitim\", \"indetidade\" e \"licenciamnto\" continuam achando.",
     "quem": "X-VIA troca a regra no buscador (função levenshtein do PostgreSQL); este teste confere se melhorou."},
]

PROPOSTAS = [
    ("Pôr o nome popular da carta na busca, com o mesmo peso do nome",
     "A carta da carteira de identidade já diz \"fazer RG\" no nome popular, mas o buscador novo não lê esse campo.",
     "rg, 2 via do rg", "X-VIA codifica (1 linha no índice). Nenhum cadastro novo.", 2),
    ("Desempatar pela Visualizações da carta",
     "O CMS já conta quantas vezes cada carta é aberta no portal novo (aba Métricas da carta, campo view_count), e a "
     "API do portal já usa esse número para os \"Mais acessados\". Somado à nota da busca, ele põe na frente o serviço "
     "mais procurado quando vários têm a palavra no nome, como os 27 de IPVA. Hoje está em 0 porque o portal novo "
     "ainda não está em produção: até ter uso, começar com os acessos de cada carta no Matomo do portal antigo. "
     "Cuidado já registrado no CMS: ordenar por esse campo põe primeiro quem não tem métrica (NULLS FIRST), "
     "então serviço sem visita precisa contar como zero.",
     "ipva", "X-VIA soma a métrica à nota; SGD manda os acessos do Matomo para começar.", 1),
    ("Curar as palavras-chave a partir das buscas do Matomo, todo mês",
     "Pegar as buscas mais feitas e as que não levaram a clique e pôr o termo do cidadão na palavra-chave da carta certa.",
     "rg, indetidade, matrícula escolar", "SGD e órgão curam no CMS. Sem código.", None),
    ("Sinônimos e siglas",
     "Uma lista curta e mantida pela SGD: RG = carteira de identidade = CIN; CNH = habilitação; IE = inscrição estadual.",
     "rg, 2 via do rg, indetidade", "SGD mantém a lista; X-VIA liga no dicionário de busca.", 2),
    ("Erro de digitação só com poucas letras de diferença",
     "Hoje basta a palavra começar com as mesmas letras: \"paulo\" casa \"pagamento\", \"pizza\" casa \"piano\". "
     "A regra passa a contar quantas letras faltam para a palavra do nome ou da palavra-chave: até 1 em palavra de "
     "3 a 5 letras, até 2 em palavra maior. A descrição sai da tolerância a erro. \"bolitim\", \"indetidade\" e "
     "\"licenciamnto\" continuam achando; \"arvri\" deixa de achar \"árvore\".",
     "carnaval, aline, sao paulo, pizza",
     "X-VIA troca a regra (função levenshtein, no lugar do limite wthresh) e o teste deste projeto confere.", 3),
    ("Mostrar categoria e órgão como filtro na página de resultado",
     "O gateway já aceita categoria e órgão. Com o filtro na tela, quem busca \"nota fiscal\" (22 serviços) chega mais rápido.",
     "nota fiscal, inscrição estadual", "X-VIA (tela do portal). Dado já existe na carta.", None),
]
PROPOSTAS.sort(key=lambda p: p[4] or 9)  # o que corrige furo vem primeiro


def e(t):
    return html.escape(str(t))


def placar(casos, lado):
    c = Counter(x[lado]["resultado"] for x in casos)
    return sum(c[k] for k in ACERTO), c


def selo(res):
    return f'<span class="selo {COR.get(res, "meio")}">{e(res)}</span>'


def lista(nomes, esperado):
    from buscar import normalizar
    alvos = [normalizar(x) for x in esperado]
    itens = []
    for i, n in enumerate(nomes[:3], 1):
        marca = " class=\"alvo\"" if any(a in normalizar(n) for a in alvos) else ""
        itens.append(f"<li{marca}>{e(n)}</li>")
    return f"<ol>{''.join(itens)}</ol>" if itens else '<span class="vazio">nada</span>'


PESQUISA = {"antigo": "https://www.ms.gov.br/buscar/q={}", "novo": "https://portal.dev.pgd.ms.gov.br/servicos?q={}"}


def pesquisar(termo, portal):
    """Botão que abre a busca já feita no portal, para refazer com um clique."""
    url = PESQUISA[portal].format(quote(termo, safe=""))
    return f'<a class="pesquisar" href="{e(url)}" target="_blank" rel="noopener">pesquisar no {portal} ↗</a>'


def video(lado):
    if not lado.get("video"):
        return ""
    v = e(lado["video"])
    return (f'<video src="{v}" controls preload="metadata" muted playsinline></video>'
            f'<a class="abrir" href="{v}" target="_blank">abrir vídeo em tela cheia</a>')


def marca(res):
    """Resultado curto, com símbolo e texto (não depende só da cor)."""
    if res == "certo":
        return '<span class="selo ok">✓ não trouxe nada</span>'
    if res in ACERTO:
        return '<span class="selo ok">✓ acertou</span>'
    if res == "até o 10º":
        return '<span class="selo meio">≈ só até o 10º</span>'
    if res == "falso positivo":
        return '<span class="selo ruim">✗ trouxe serviço</span>'
    return '<span class="selo ruim">✗ não achou</span>'


def doc(nome):
    """Renderiza um .md de docs/ (fonte única: o mesmo arquivo anexado no TFS)."""
    import markdown
    texto = (AQUI / "docs" / nome).read_text(encoding="utf-8")
    return markdown.markdown(texto, extensions=["tables"])


def gerar(dados):
    casos = dados["casos"]
    for i, c in enumerate(casos, 1):
        c["n"] = i
    n = len(casos)
    ac_a, _ = placar(casos, "antigo")
    ac_n, _ = placar(casos, "novo")
    ok = lambda c, lado: c[lado]["resultado"] in ACERTO
    ganhou = [c for c in casos if ok(c, "novo") and not ok(c, "antigo")]
    perdeu = [c for c in casos if ok(c, "antigo") and not ok(c, "novo")]
    por_termo = {c["termo"]: c for c in casos}
    erros = [c["termo"] for c in casos if c["novo"]["erro"]]
    sim = [c["termo"] for c in casos if c["antigo"].get("modo") == "simulado"]
    aviso = (f'<p class="aviso">O buscador novo deu erro em: {e(", ".join(erros))}.</p>' if erros else "")
    origem_antigo = ("O antigo é o portal real (www.ms.gov.br), lido da tela durante a gravação."
                     + (f" Nestas buscas a gravação falhou e o antigo foi simulado: {e(', '.join(sim))}." if sim else ""))
    termo_link = lambda c: f'<a class="ir" href="#b{c["n"]}">{e(c["termo"])}</a>'

    # --- os 3 furos
    furos = ""
    for k, f in enumerate(FUROS, 1):
        cs = [por_termo[t] for t in f["termos"] if t in por_termo]
        provas = "".join(
            f'<li>{termo_link(c)} <small>{c["visitas"]:,} buscas</small> · novo: {marca(c["novo"]["resultado"])}'.replace(",", ".") +
            f' <small>1º resultado: {e((c["novo"]["nomes"] or ["nada"])[0])}</small><br>'
            f'{pesquisar(c["termo"], "novo")} '
            + (f'<a class="pesquisar" href="{e(c["novo"]["video"])}" target="_blank">ver vídeo ▶</a>' if c["novo"].get("video") else "")
            + "</li>" for c in cs)
        furos += (f'<article class="furo"><span class="num">{k}</span><h3>{e(f["titulo"])}</h3>'
                  f'<p>{e(f["o_que"])}</p><ul class="provas">{provas}</ul>'
                  f'<p class="correcao"><b>Como corrigir:</b> {e(f["correcao"])}<br><small><b>Quem faz:</b> {e(f["quem"])}</small></p>'
                  f'</article>')

    # --- as 30 buscas por tipo
    tipos = ""
    for g, (nome, explica) in GRUPOS.items():
        cs = [c for c in casos if c["grupo"] == g]
        if not cs:
            continue
        a, b = sum(ok(c, "antigo") for c in cs), sum(ok(c, "novo") for c in cs)
        linhas_g = "".join(
            f'<tr><td>{termo_link(c)}</td><td>{marca(c["antigo"]["resultado"])}</td>'
            f'<td>{marca(c["novo"]["resultado"])}</td></tr>' for c in cs)
        tipos += (f'<article class="tipo"><h3>{e(nome)}</h3><p class="conta-tipo">O antigo acertou <b>{a} de {len(cs)}</b>; '
                  f'o novo, <b>{b} de {len(cs)}</b>.</p><p><small>{e(explica)}</small></p>'
                  f'<table class="mini"><tr><th>Busca</th><th>Antigo</th><th>Novo</th></tr>{linhas_g}</table></article>')

    linhas = "".join(
        f'<tr id="b{c["n"]}"><td><b>{e(c["termo"])}</b><br><small>{e(GRUPOS.get(c["grupo"], (c["grupo"],))[0])} · '
        f'{c["visitas"]} buscas</small></td>'
        f"<td><small>{e(' ou '.join(c['esperado']) or 'nenhum serviço')}</small></td>"
        f"<td>{selo(c['antigo']['resultado'])} {pesquisar(c['termo'], 'antigo')}{lista(c['antigo']['nomes'], c['esperado'])}{video(c['antigo'])}</td>"
        f"<td>{selo(c['novo']['resultado'])}<small> {c['novo']['total']} result.</small> {pesquisar(c['termo'], 'novo')}"
        f"{lista(c['novo']['nomes'], c['esperado'])}{video(c['novo'])}</td></tr>"
        for c in casos)

    roteiro = "".join(
        f'<li><label><input type="checkbox" data-k="{e(t)}"> <b>{e(t)}</b> — deve aparecer: '
        f'{e(" ou ".join(por_termo[t]["esperado"]) or "nenhum serviço")}</label> {pesquisar(t, "novo")}</li>'
        for t in ROTEIRO if t in por_termo)

    propostas = "".join(
        f'<article><h3>{e(t)}</h3>' + (f'<span class="tag">corrige o furo {f}</span>' if f else "")
        + f"<p>{e(o)}</p><p><small><b>Buscas do teste que resolve:</b> {e(b)}<br>"
        f"<b>Quem faz:</b> {e(q)}</small></p></article>" for t, o, b, q, f in PROPOSTAS)

    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Buscador do portal</title>
<style>/*__TOKENS__*/</style>
<style>
/* tema claro fixo, só tokens do Design System MS (ds-tokens.css) */
:root{{color-scheme:light;--azul:var(--ds-color-brand-skyline);--verde:var(--ds-color-brand-forest-0);
--fundo:var(--ds-color-surface-tint);--card:var(--ds-color-surface);--texto:var(--ds-color-text-default);
--suave:var(--ds-color-text-muted);--linha:var(--ds-color-border)}}
*{{box-sizing:border-box}}body{{margin:0;font-family:var(--ds-font-family-sans);font-size:16px;line-height:1.55;background:var(--fundo);color:var(--texto)}}
h1,h2,h3{{font-family:var(--ds-font-family-heading);line-height:1.25}}
main{{max-width:1100px;margin:0 auto;padding:16px}}h1{{color:var(--azul);margin:.2em 0;font-size:1.6em}}
h2{{font-size:1.3em;margin:1.6em 0 .5em}}
header.faixa{{height:6px;background:linear-gradient(90deg,var(--ds-color-brand-skyline) 0 40%,var(--ds-color-brand-forest) 40% 70%,var(--ds-color-brand-golden) 70% 85%,var(--ds-color-brand-leaf) 85%)}}
.sub{{color:var(--suave);margin:0 0 16px}}a{{color:var(--azul)}}nav{{display:flex;flex-wrap:wrap;gap:6px;margin:16px 0}}
nav button{{border:1px solid var(--linha);background:var(--card);color:var(--texto);padding:8px 14px;border-radius:20px;cursor:pointer;font:inherit}}
nav button[aria-selected=true]{{background:var(--azul);color:#fff;border-color:var(--azul)}}
section{{display:none}}section.ativa{{display:block}}
.pergunta{{color:var(--suave);text-transform:uppercase;letter-spacing:.06em;font-size:.8em;font-weight:700;margin:0}}
.resposta{{font-size:1.55em;margin:.2em 0 .6em;color:var(--texto)}}.resposta b{{color:var(--azul)}}
.barras{{background:var(--card);border:1px solid var(--linha);border-radius:var(--ds-radius-md);padding:16px;display:grid;gap:10px}}
.barra{{display:grid;grid-template-columns:150px 1fr 100px;gap:10px;align-items:center}}
.trilho{{height:22px;background:var(--ds-color-neutral-100);border-radius:var(--ds-radius-huge);overflow:hidden}}
.enche{{height:100%;border-radius:var(--ds-radius-huge)}}.enche.a{{background:var(--ds-color-neutral-400)}}.enche.n{{background:var(--azul)}}
.barra b{{font-size:1.2em}}.barras p{{margin:0;font-size:.92em}}
.medimos{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin-top:12px}}
.medimos div{{background:var(--card);border:1px solid var(--linha);border-radius:var(--ds-radius-md);padding:12px 14px;font-size:.92em}}
.medimos b{{display:block;color:var(--azul)}}
article{{background:var(--card);border:1px solid var(--linha);border-radius:var(--ds-radius-md);padding:14px 16px;margin-bottom:12px;position:relative}}
article h3{{margin:.1em 0 .4em;color:var(--azul);font-size:1.08em}}
.furo{{border-left:5px solid var(--ds-color-status-danger-fg);padding-left:56px}}
.num{{position:absolute;left:14px;top:14px;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;
background:var(--ds-color-status-danger-bg);color:var(--ds-color-status-danger-fg);font-weight:800}}
.provas{{list-style:none;padding:0;margin:8px 0}}.provas li{{padding:6px 0;border-top:1px dashed var(--linha)}}
.correcao{{background:var(--ds-color-primary-50);border-radius:var(--ds-radius-sm);padding:8px 10px;margin:8px 0 0}}
.tipos{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}}
.conta-tipo{{margin:0;font-size:1.02em}}.tipo p{{margin:.2em 0}}
table{{border-collapse:collapse;width:100%;background:var(--card)}}
th,td{{border-bottom:1px solid var(--linha);padding:8px;text-align:left;vertical-align:top}}
th{{background:var(--azul);color:#fff}}table.mini th{{background:var(--ds-color-primary-50);color:var(--texto);font-size:.85em}}
table.mini td{{padding:5px 8px;font-size:.92em}}
.rolar{{overflow-x:auto}}ol{{margin:4px 0 0;padding-left:18px;font-size:.88em}}li.alvo{{font-weight:700;color:var(--verde)}}
.selo{{display:inline-block;padding:1px 8px;border-radius:var(--ds-radius-huge);font-size:.82em;font-weight:600;white-space:nowrap}}
.ok{{background:var(--ds-color-status-success-bg);color:var(--ds-color-status-success-fg)}}
.meio{{background:var(--ds-color-status-warning-bg);color:var(--ds-color-status-warning-fg)}}
.ruim{{background:var(--ds-color-status-danger-bg);color:var(--ds-color-status-danger-fg)}}
.tag{{display:inline-block;margin-bottom:4px;padding:1px 8px;border-radius:var(--ds-radius-huge);font-size:.78em;font-weight:700;
background:var(--ds-color-status-danger-bg);color:var(--ds-color-status-danger-fg)}}
.vazio{{color:var(--suave);font-size:.88em}}small{{color:var(--suave)}}
.aviso{{background:var(--ds-color-status-warning-bg);color:var(--ds-color-status-warning-fg);padding:10px;border-radius:var(--ds-radius-sm)}}
.rodape{{font-size:.85em;color:var(--suave);margin-top:18px}}
td video{{display:block;width:100%;max-width:420px;margin-top:8px;border:1px solid var(--linha);border-radius:var(--ds-radius-sm);background:var(--ds-color-neutral-100)}}
a.abrir{{display:inline-block;margin-top:4px;font-size:.85em}}
a.pesquisar{{display:inline-block;margin:2px 0;padding:2px 10px;border:1px solid var(--ds-color-border-accent);
border-radius:var(--ds-radius-huge);background:var(--ds-color-primary-50);color:var(--azul);font-size:.8em;
font-weight:600;text-decoration:none;white-space:nowrap}}
a.pesquisar:hover,a.pesquisar:focus-visible{{background:var(--azul);color:var(--ds-color-neutral-0);outline:none}}
tr:target td{{background:var(--ds-color-primary-50)}}
.doc{{background:var(--card);border:1px solid var(--linha);border-radius:var(--ds-radius-md);padding:4px 20px 12px;margin-bottom:16px}}
.doc h1{{font-size:1.3em}}.doc h2{{font-size:1.1em}}.doc table{{font-size:.92em}}
.doc code{{background:var(--ds-color-neutral-100);padding:0 4px;border-radius:4px;font-size:.88em}}
#roteiro li{{margin:8px 0}}#roteiro input{{transform:scale(1.3);margin-right:6px}}
@media (max-width:600px){{.barra{{grid-template-columns:1fr 90px}}.barra b{{white-space:nowrap}}.barra span.rot{{grid-column:1/-1}}.furo{{padding-left:16px;padding-top:52px}}}}
</style></head><body><header class="faixa"></header><main>
<h1>Buscador do portal: antigo × novo</h1>
<p class="sub">Teste de {e(dados["data"])} · PBI <a href="https://tfs.sgi.ms.gov.br/tfs/Global/XVIA/_workitems/edit/1384469" target="_blank">#1384469</a></p>
{aviso}
<nav role="tablist">
<button role="tab" data-aba="resumo" aria-selected="true">Resumo</button>
<button role="tab" data-aba="buscas">Busca por busca</button>
<button role="tab" data-aba="como">Como funciona</button>
<button role="tab" data-aba="roteiro">Roteiro para testar</button>
<button role="tab" data-aba="evolucao">Evolução sem IA</button>
</nav>

<section id="resumo" class="ativa">
<p class="pergunta">A pergunta</p>
<p>O buscador do portal novo acha o serviço que o cidadão procura melhor que o buscador do portal antigo?</p>
<p class="pergunta">A resposta</p>
<p class="resposta"><b>Sim.</b> Nas mesmas {n} buscas reais, o novo achou o serviço certo em <b>{ac_n}</b> e o antigo, em
{ac_a}. <b>Mas a X-VIA precisa corrigir {len(FUROS)} furos</b> antes de o novo substituir o antigo.</p>
<div class="barras">
<div class="barra"><span class="rot">Portal antigo</span><div class="trilho"><div class="enche a" style="width:{ac_a / n * 100:.0f}%"></div></div><b>{ac_a} de {n}</b></div>
<div class="barra"><span class="rot">Portal novo</span><div class="trilho"><div class="enche n" style="width:{ac_n / n * 100:.0f}%"></div></div><b>{ac_n} de {n}</b></div>
<p>O novo acertou <b>{len(ganhou)} buscas que o antigo errava</b> ({e(", ".join(c["termo"] for c in ganhou))})
e errou <b>{len(perdeu)} que o antigo acertava</b> ({e(", ".join(c["termo"] for c in perdeu)) or "nenhuma"}).</p>
</div>
<div class="medimos">
<div><b>Buscas reais</b>{n} buscas que cidadãos digitaram no portal antigo entre junho e novembro de 2026 (Matomo), inclusive as que deram errado.</div>
<div><b>O que conta como acerto</b>O serviço certo aparece entre os 3 primeiros resultados. Nas buscas sem sentido, acertar é não trazer nada.</div>
<div><b>Com vídeo</b>Cada busca foi gravada nos dois portais. Veja na aba "Busca por busca" ou clique no nome da busca.</div>
</div>

<h2>Os {len(FUROS)} furos que a X-VIA precisa corrigir</h2>
{furos}

<h2>As {n} buscas, por tipo</h2>
<div class="tipos">{tipos}</div>
<p class="rodape">{origem_antigo} O novo foi chamado no ambiente de desenvolvimento (portal.dev.pgd.ms.gov.br).
"Só até o 10º" = o serviço certo aparece, mas abaixo do 3º lugar.</p>
</section>

<section id="buscas">
<p>Cada linha mostra os 3 primeiros resultados de cada portal (em verde, o serviço certo), o vídeo da busca e um botão para
refazer a busca agora.</p>
<div class="rolar"><table>
<tr><th>Busca</th><th>Serviço esperado</th><th>Antigo (3 primeiros)</th><th>Novo (3 primeiros)</th></tr>{linhas}
</table></div><p><small>"não achou" = fora dos 10 primeiros.</small></p></section>

<section id="como">
<p>Como cada buscador decide o que mostrar, em linguagem simples. Os mesmos documentos estão anexados no PBI.</p>
<div class="doc">{doc("as-is-eds.md")}</div>
<div class="doc">{doc("como-funciona.md")}</div>
</section>

<section id="roteiro">
<p>Abra o portal novo pelo botão, veja se o serviço esperado aparece entre os 3 primeiros e marque.
As marcações ficam só neste navegador.</p>
<ol id="roteiro">{roteiro}</ol><p id="conta"></p>
</section>

<section id="evolucao">
<p>Dá para melhorar sem IA, só com o que a carta, o CMS e o Matomo já têm. As primeiras propostas corrigem os furos.
Depois de cada mudança da X-VIA, o teste roda de novo e o placar mostra se melhorou.</p>
{propostas}
</section>
</main>
<script>
function abrir(aba){{
 document.querySelectorAll('nav button').forEach(x=>x.setAttribute('aria-selected',x.dataset.aba===aba));
 document.querySelectorAll('main > section').forEach(s=>s.classList.toggle('ativa',s.id===aba));}}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>abrir(b.dataset.aba));
document.querySelectorAll('a.ir').forEach(a=>a.onclick=()=>{{abrir('buscas');
 setTimeout(()=>document.querySelector(a.getAttribute('href')).scrollIntoView({{block:'start'}}),0);}});
const caixas=[...document.querySelectorAll('#roteiro input')];
function conta(){{document.getElementById('conta').textContent=caixas.filter(c=>c.checked).length+' de '+caixas.length+' ok';}}
caixas.forEach(c=>{{try{{c.checked=localStorage.getItem('busca:'+c.dataset.k)==='1'}}catch(_){{}}
 c.onchange=()=>{{try{{localStorage.setItem('busca:'+c.dataset.k,c.checked?'1':'0')}}catch(_){{}};conta();}};}});conta();
</script></body></html>"""


def main():
    ultimo = sorted((AQUI / "saida").glob("*/resultados.json"))[-1]  # rodada mais recente
    dados = json.loads(ultimo.read_text(encoding="utf-8"))
    destino = ultimo.with_name("buscador.html")
    tokens = (AQUI / "ds-tokens.css").read_text(encoding="utf-8")
    destino.write_text(gerar(dados).replace("/*__TOKENS__*/", tokens), encoding="utf-8")
    # raiz do GitHub Pages abre a rodada mais recente
    rel = destino.relative_to(AQUI).as_posix()
    (AQUI / "index.html").write_text(
        f'<!doctype html><meta charset="utf-8"><title>Buscador do portal</title>'
        f'<meta http-equiv="refresh" content="0; url={rel}"><a href="{rel}">Abrir a rodada mais recente</a>\n',
        encoding="utf-8")
    print("gravado:", destino)


if __name__ == "__main__":
    main()
