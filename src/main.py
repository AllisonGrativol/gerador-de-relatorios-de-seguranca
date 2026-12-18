#!/usr/bin/env python3
"""Gerador de Relatórios de Segurança — ferramenta educacional e defensiva.

Transforma achados de segurança (JSON) de um teste **autorizado** em um
relatório profissional em Markdown e/ou HTML autocontido: resumo executivo,
contagem por severidade, score de risco, tabela ordenada, detalhe de cada
achado e plano de correção priorizado.

USO ÉTICO OBRIGATÓRIO: relate somente achados de sistemas seus, de laboratório
local ou de alvos com autorização expressa e escopo documentado. Nunca coloque
senhas, tokens ou dados pessoais reais nas evidências — use evidências
redigidas (trechos mascarados). O modo ``--exemplo`` usa apenas dados
fictícios, sem rede.

Somente biblioteca padrão do Python 3.10+. Nenhuma dependência externa.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

AVISO_ETICO = (
    "USO ÉTICO: esta ferramenta é educacional e defensiva. Relate somente "
    "achados de sistemas seus, de laboratório local ou de alvos com "
    "autorização expressa e escopo documentado. Nunca inclua senhas, tokens "
    "ou dados pessoais reais nas evidências — use trechos redigidos."
)

# Severidades aceitas, da mais grave para a menos grave, com o peso de cada
# uma no score de risco (soma dos pesos, limitada a 100).
SEVERIDADES = ["critica", "alta", "media", "baixa", "informativa"]
ROTULOS = {
    "critica": "Crítica",
    "alta": "Alta",
    "media": "Média",
    "baixa": "Baixa",
    "informativa": "Informativa",
}
PESOS = {"critica": 25, "alta": 15, "media": 8, "baixa": 3, "informativa": 1}
_ORDEM = {nome: indice for indice, nome in enumerate(SEVERIDADES)}

CAMPOS_OBRIGATORIOS = ["titulo", "severidade", "descricao", "recomendacao"]
CAMPOS_OPCIONAIS = ["evidencia", "alvo", "categoria"]


def _sem_acentos(texto: str) -> str:
    """Remove acentos para aceitar 'crítica' e 'critica' igualmente."""
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def normalizar_severidade(valor: object, contexto: str = "achado") -> str:
    """Normaliza a severidade ou levanta ValueError com as opções válidas."""
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(
            f"{contexto}: campo 'severidade' é obrigatório e deve ser texto "
            f"(opções: {', '.join(SEVERIDADES)})."
        )
    nome = _sem_acentos(valor.strip().lower())
    # Aceita também a forma masculina/abreviada mais comum.
    nome = {"critico": "critica", "medio": "media", "info": "informativa"}.get(
        nome, nome
    )
    if nome not in PESOS:
        raise ValueError(
            f"{contexto}: severidade inválida: {valor!r}. "
            f"Opções válidas: {', '.join(SEVERIDADES)}."
        )
    return nome


def _texto_obrigatorio(dados: dict, campo: str, contexto: str) -> str:
    valor = dados.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(
            f"{contexto}: campo '{campo}' é obrigatório e deve ser um texto "
            "não vazio."
        )
    return valor.strip()


def _texto_opcional(dados: dict, campo: str, contexto: str) -> str:
    valor = dados.get(campo, "")
    if valor is None:
        return ""
    if not isinstance(valor, str):
        raise ValueError(f"{contexto}: campo '{campo}' deve ser texto.")
    return valor.strip()


def validar_achado(dados: object, indice: int, alvo_padrao: str) -> dict:
    """Valida e normaliza um achado do JSON de entrada."""
    contexto = f"achado nº {indice + 1}"
    if not isinstance(dados, dict):
        raise ValueError(f"{contexto}: cada achado deve ser um objeto JSON.")
    achado = {
        campo: _texto_obrigatorio(dados, campo, contexto)
        for campo in ["titulo", "descricao", "recomendacao"]
    }
    achado["severidade"] = normalizar_severidade(
        dados.get("severidade"), contexto
    )
    for campo in CAMPOS_OPCIONAIS:
        achado[campo] = _texto_opcional(dados, campo, contexto)
    if not achado["alvo"]:
        achado["alvo"] = alvo_padrao
    return achado


def validar_relatorio(dados: object) -> dict:
    """Valida a entrada inteira e devolve o relatório normalizado.

    Formato aceito (objeto)::

        {
          "titulo": "Relatório ...",        // opcional
          "alvo": "laboratorio.local",      // opcional (alvo autorizado)
          "autor": "Equipe interna",        // opcional
          "data": "2026-12-17",             // opcional (AAAA-MM-DD)
          "achados": [
            {"titulo": "...", "severidade": "alta", "descricao": "...",
             "evidencia": "... (redigida)", "recomendacao": "...",
             "alvo": "...", "categoria": "..."}
          ]
        }

    Também aceita uma lista simples de achados: ``[{...}, {...}]``.
    """
    if isinstance(dados, list):
        dados = {"achados": dados}
    if not isinstance(dados, dict):
        raise ValueError(
            "a entrada deve ser um objeto JSON com a lista 'achados' "
            "(ou uma lista de achados)."
        )
    brutos = dados.get("achados")
    if not isinstance(brutos, list) or not brutos:
        raise ValueError(
            "campo 'achados' é obrigatório e deve ser uma lista com pelo "
            "menos um achado."
        )
    relatorio = {
        "titulo": _texto_opcional(dados, "titulo", "relatório")
        or "Relatório de Segurança",
        "alvo": _texto_opcional(dados, "alvo", "relatório")
        or "alvo autorizado não informado",
        "autor": _texto_opcional(dados, "autor", "relatório"),
        "data": _texto_opcional(dados, "data", "relatório"),
    }
    if relatorio["data"]:
        _validar_data(relatorio["data"])
    relatorio["achados"] = [
        validar_achado(item, i, relatorio["alvo"])
        for i, item in enumerate(brutos)
    ]
    return relatorio


def _validar_data(valor: str) -> str:
    try:
        date.fromisoformat(valor)
    except ValueError:
        raise ValueError(
            f"data inválida: {valor!r}. Use o formato AAAA-MM-DD "
            "(ex.: 2026-12-17)."
        ) from None
    return valor


def carregar_entrada(caminho: str | Path) -> dict:
    """Lê o JSON de entrada do arquivo e devolve o relatório validado."""
    texto = Path(caminho).read_text(encoding="utf-8")
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as erro:
        raise ValueError(
            f"JSON inválido em {caminho}: {erro.msg} "
            f"(linha {erro.lineno}, coluna {erro.colno})."
        ) from None
    return validar_relatorio(dados)


def ordenar_achados(achados: list[dict]) -> list[dict]:
    """Ordena por severidade (crítica primeiro) e depois por título."""
    return sorted(
        achados, key=lambda a: (_ORDEM[a["severidade"]], a["titulo"].lower())
    )


def contagem_por_severidade(achados: list[dict]) -> dict[str, int]:
    """Conta os achados de cada severidade (inclui zeros)."""
    contagem = Counter(a["severidade"] for a in achados)
    return {nome: contagem.get(nome, 0) for nome in SEVERIDADES}


def score_risco(achados: list[dict]) -> int:
    """Score de 0 a 100: soma dos pesos das severidades, limitada a 100."""
    return min(100, sum(PESOS[a["severidade"]] for a in achados))


def nivel_risco(score: int) -> str:
    """Traduz o score em um nível qualitativo."""
    if score == 0:
        return "nenhum"
    if score < 20:
        return "baixo"
    if score < 50:
        return "moderado"
    if score < 80:
        return "alto"
    return "crítico"


def _resumo(relatorio: dict) -> dict:
    """Calcula uma vez os números usados pelos dois formatos de saída."""
    ordenados = ordenar_achados(relatorio["achados"])
    score = score_risco(ordenados)
    return {
        "achados": ordenados,
        "contagem": contagem_por_severidade(ordenados),
        "score": score,
        "nivel": nivel_risco(score),
        "total": len(ordenados),
        "data": relatorio["data"] or date.today().isoformat(),
    }


def _celula_md(texto: str) -> str:
    """Escapa o que quebraria uma célula de tabela Markdown."""
    return texto.replace("|", "\\|").replace("\n", " ")


def gerar_markdown(relatorio: dict) -> str:
    """Gera o relatório completo em Markdown."""
    r = _resumo(relatorio)
    linhas = [f"# {relatorio['titulo']}", ""]
    linhas.append(f"- **Alvo autorizado:** {relatorio['alvo']}")
    linhas.append(f"- **Data:** {r['data']}")
    if relatorio["autor"]:
        linhas.append(f"- **Autor:** {relatorio['autor']}")
    linhas += ["", "## Resumo executivo", ""]
    linhas.append(
        f"Foram registrados **{r['total']} achado(s)** no alvo autorizado "
        f"`{relatorio['alvo']}`. O score de risco é **{r['score']}/100** "
        f"(nível **{r['nivel']}**), calculado pela soma dos pesos das "
        "severidades (crítica=25, alta=15, média=8, baixa=3, "
        "informativa=1), limitada a 100."
    )
    linhas += ["", "| Severidade | Quantidade |", "| --- | ---: |"]
    for nome in SEVERIDADES:
        linhas.append(f"| {ROTULOS[nome]} | {r['contagem'][nome]} |")
    linhas += ["", "## Achados (do mais grave para o menos grave)", ""]
    linhas.append("| # | Severidade | Título | Alvo |")
    linhas.append("| ---: | --- | --- | --- |")
    for i, a in enumerate(r["achados"], 1):
        linhas.append(
            f"| {i} | {ROTULOS[a['severidade']]} | {_celula_md(a['titulo'])} "
            f"| {_celula_md(a['alvo'])} |"
        )
    linhas += ["", "## Detalhe dos achados", ""]
    for i, a in enumerate(r["achados"], 1):
        linhas.append(f"### {i}. {a['titulo']} — {ROTULOS[a['severidade']]}")
        linhas.append("")
        linhas.append(f"- **Alvo autorizado:** {a['alvo']}")
        if a["categoria"]:
            linhas.append(f"- **Categoria:** {a['categoria']}")
        linhas += ["", f"**Descrição:** {a['descricao']}", ""]
        if a["evidencia"]:
            # Evidência como texto comum (sem bloco de código) para nenhum
            # conteúdo quebrar a estrutura do relatório.
            linhas += [f"**Evidência (redigida):** {a['evidencia']}", ""]
        linhas += [f"**Recomendação:** {a['recomendacao']}", ""]
    linhas += ["## Plano de correção priorizado", ""]
    for i, a in enumerate(r["achados"], 1):
        linhas.append(
            f"{i}. **[{ROTULOS[a['severidade']]}] {a['titulo']}** — "
            f"{a['recomendacao']}"
        )
    linhas += [
        "",
        "---",
        "",
        "> Relatório gerado localmente, sem envio de dados a terceiros. "
        "Uso educacional e defensivo: somente sistemas próprios, laboratório "
        "ou alvos com autorização expressa e escopo documentado. Evidências "
        "devem estar redigidas, sem senhas, tokens ou dados pessoais reais.",
        "",
    ]
    return "\n".join(linhas)


_CORES = {
    "critica": "#b91c1c",
    "alta": "#ea580c",
    "media": "#d97706",
    "baixa": "#2563eb",
    "informativa": "#4b5563",
}


def gerar_html(relatorio: dict) -> str:
    """Gera o relatório em HTML autocontido (CSS embutido, sem rede).

    Todo texto vindo da entrada passa por ``html.escape`` — um título com
    ``<script>`` aparece como texto, nunca como código executável.
    """
    r = _resumo(relatorio)
    esc = html.escape
    linhas_contagem = "\n".join(
        f'<tr><td><span class="selo" style="background:{_CORES[nome]}">'
        f"{ROTULOS[nome]}</span></td><td>{r['contagem'][nome]}</td></tr>"
        for nome in SEVERIDADES
    )
    linhas_tabela = "\n".join(
        f"<tr><td>{i}</td>"
        f'<td><span class="selo" style="background:{_CORES[a["severidade"]]}">'
        f"{ROTULOS[a['severidade']]}</span></td>"
        f"<td>{esc(a['titulo'])}</td><td>{esc(a['alvo'])}</td></tr>"
        for i, a in enumerate(r["achados"], 1)
    )
    detalhes = []
    for i, a in enumerate(r["achados"], 1):
        bloco = [
            f"<h3>{i}. {esc(a['titulo'])} — {ROTULOS[a['severidade']]}</h3>",
            f"<p><strong>Alvo autorizado:</strong> {esc(a['alvo'])}</p>",
        ]
        if a["categoria"]:
            bloco.append(
                f"<p><strong>Categoria:</strong> {esc(a['categoria'])}</p>"
            )
        bloco.append(f"<p><strong>Descrição:</strong> {esc(a['descricao'])}</p>")
        if a["evidencia"]:
            bloco.append(
                "<p><strong>Evidência (redigida):</strong> "
                f"<code>{esc(a['evidencia'])}</code></p>"
            )
        bloco.append(
            f"<p><strong>Recomendação:</strong> {esc(a['recomendacao'])}</p>"
        )
        detalhes.append("\n".join(bloco))
    plano = "\n".join(
        f"<li><strong>[{ROTULOS[a['severidade']]}] {esc(a['titulo'])}</strong>"
        f" — {esc(a['recomendacao'])}</li>"
        for a in r["achados"]
    )
    autor = (
        f"<p><strong>Autor:</strong> {esc(relatorio['autor'])}</p>"
        if relatorio["autor"]
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(relatorio['titulo'])}</title>
<style>
body {{ font-family: system-ui, Arial, sans-serif; margin: 2rem auto;
  max-width: 880px; padding: 0 1rem; color: #111827; line-height: 1.55; }}
table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; }}
th, td {{ border: 1px solid #d1d5db; padding: .5rem .75rem; text-align: left; }}
th {{ background: #f3f4f6; }}
.selo {{ color: #fff; border-radius: 999px; padding: .1rem .6rem;
  font-size: .85em; font-weight: 700; white-space: nowrap; }}
.score {{ font-size: 1.25rem; }}
code {{ background: #f3f4f6; padding: .1rem .35rem; border-radius: .3rem; }}
.rodape {{ color: #4b5563; font-size: .9em; border-top: 1px solid #d1d5db;
  margin-top: 2rem; padding-top: 1rem; }}
</style>
</head>
<body>
<h1>{esc(relatorio['titulo'])}</h1>
<p><strong>Alvo autorizado:</strong> {esc(relatorio['alvo'])}</p>
<p><strong>Data:</strong> {esc(r['data'])}</p>
{autor}
<h2>Resumo executivo</h2>
<p>Foram registrados <strong>{r['total']} achado(s)</strong> no alvo
autorizado. O score de risco é <span class="score"><strong>{r['score']}/100
</strong></span> (nível <strong>{esc(r['nivel'])}</strong>), calculado pela
soma dos pesos das severidades (crítica=25, alta=15, média=8, baixa=3,
informativa=1), limitada a 100.</p>
<table>
<tr><th>Severidade</th><th>Quantidade</th></tr>
{linhas_contagem}
</table>
<h2>Achados (do mais grave para o menos grave)</h2>
<table>
<tr><th>#</th><th>Severidade</th><th>Título</th><th>Alvo</th></tr>
{linhas_tabela}
</table>
<h2>Detalhe dos achados</h2>
{chr(10).join(detalhes)}
<h2>Plano de correção priorizado</h2>
<ol>
{plano}
</ol>
<p class="rodape">Relatório gerado localmente, sem envio de dados a terceiros.
Uso educacional e defensivo: somente sistemas próprios, laboratório ou alvos
com autorização expressa e escopo documentado. Evidências devem estar
redigidas, sem senhas, tokens ou dados pessoais reais.</p>
</body>
</html>
"""


def dados_exemplo() -> dict:
    """Achados 100% fictícios para demonstração (nenhum alvo real)."""
    return validar_relatorio(
        {
            "titulo": "Relatório de Segurança — Laboratório (exemplo fictício)",
            "alvo": "laboratorio.local (fictício)",
            "autor": "Equipe de estudos",
            "achados": [
                {
                    "titulo": "Cookie de sessão sem atributos Secure e HttpOnly",
                    "severidade": "alta",
                    "categoria": "Configuração web",
                    "descricao": "O cookie de sessão do laboratório é emitido "
                    "sem os atributos Secure e HttpOnly, o que enfraquece a "
                    "proteção da sessão em trânsito e no navegador.",
                    "evidencia": "Set-Cookie: sessao=<redigido>; Path=/ "
                    "(sem Secure, sem HttpOnly)",
                    "recomendacao": "Emitir o cookie com Secure, HttpOnly e "
                    "SameSite=Lax (ou Strict, se o fluxo permitir) e revisar "
                    "os demais cookies da aplicação.",
                },
                {
                    "titulo": "Cabeçalho HSTS ausente",
                    "severidade": "media",
                    "categoria": "Configuração web",
                    "descricao": "As respostas HTTPS do laboratório não "
                    "incluem Strict-Transport-Security, então o navegador "
                    "não é instruído a exigir HTTPS nas próximas visitas.",
                    "evidencia": "Resposta 200 sem o cabeçalho "
                    "Strict-Transport-Security (captura redigida).",
                    "recomendacao": "Adicionar Strict-Transport-Security com "
                    "max-age adequado após confirmar que todo o site "
                    "funciona em HTTPS.",
                },
                {
                    "titulo": "Política de senhas fraca nas contas de estudo",
                    "severidade": "media",
                    "categoria": "Autenticação",
                    "descricao": "O cadastro do laboratório aceita senhas "
                    "curtas e comuns, sem comprimento mínimo razoável nem "
                    "verificação contra senhas vazadas conhecidas.",
                    "evidencia": "Conta de teste fictícia criada com senha "
                    "de 6 caracteres (valor omitido).",
                    "recomendacao": "Exigir pelo menos 12 caracteres, "
                    "bloquear senhas comuns e oferecer autenticação em "
                    "dois fatores.",
                },
                {
                    "titulo": "Versão do servidor exposta em cabeçalho",
                    "severidade": "baixa",
                    "categoria": "Exposição de informação",
                    "descricao": "O cabeçalho Server revela nome e versão do "
                    "servidor, facilitando o reconhecimento do ambiente.",
                    "evidencia": "Server: ServidorExemplo/1.0 (fictício)",
                    "recomendacao": "Remover ou generalizar o cabeçalho "
                    "Server e manter o servidor sempre atualizado.",
                },
                {
                    "titulo": "Página de login responde apenas em HTTPS",
                    "severidade": "informativa",
                    "categoria": "Configuração web",
                    "descricao": "Registro positivo: o acesso HTTP à página "
                    "de login do laboratório redireciona para HTTPS.",
                    "evidencia": "GET http://laboratorio.local/login -> 301 "
                    "para https:// (fictício)",
                    "recomendacao": "Manter o redirecionamento e estendê-lo "
                    "a todas as páginas autenticadas.",
                },
            ],
        }
    )


def _traduzir_ajuda(parser: argparse.ArgumentParser) -> None:
    """Traduz os títulos automáticos do argparse para português."""
    parser._positionals.title = "argumentos posicionais"
    parser._optionals.title = "opções"
    for acao in parser._actions:
        if "-h" in acao.option_strings:
            acao.help = "mostra esta ajuda e sai"


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gerador-de-relatorios-de-seguranca",
        description=(
            "Transforma achados de segurança (JSON) de um teste autorizado "
            "em relatório em Markdown e/ou HTML autocontido, com resumo "
            "executivo, score de risco e plano de correção priorizado. "
            "Ferramenta educacional de cibersegurança defensiva."
        ),
        epilog=AVISO_ETICO + " Para demonstrar sem dados reais, use --exemplo.",
    )
    parser.add_argument(
        "entrada",
        nargs="?",
        metavar="ACHADOS.json",
        help="arquivo JSON com os achados (obrigatório, exceto com --exemplo)",
    )
    parser.add_argument(
        "--exemplo",
        action="store_true",
        help="gera o relatório a partir de achados fictícios embutidos "
        "(sem rede, nenhum alvo real)",
    )
    parser.add_argument(
        "--formato",
        choices=["md", "html", "ambos"],
        default="md",
        help="formato de saída: md, html ou ambos (padrão: md)",
    )
    parser.add_argument(
        "--saida",
        metavar="ARQUIVO",
        help="arquivo de saída (com --formato ambos, é a base: gera "
        "ARQUIVO.md e ARQUIVO.html). Sem --saida, imprime no terminal.",
    )
    parser.add_argument(
        "--titulo",
        metavar="TEXTO",
        help="sobrescreve o título do relatório",
    )
    parser.add_argument(
        "--data",
        metavar="AAAA-MM-DD",
        help="data do relatório (padrão: a do JSON, ou hoje)",
    )
    _traduzir_ajuda(parser)
    return parser


def _caminhos_saida(saida: str, formato: str) -> dict[str, Path]:
    """Resolve os arquivos de saída de cada formato pedido."""
    base = Path(saida)
    if formato == "ambos":
        if base.suffix.lower() in {".md", ".html", ".htm"}:
            base = base.with_suffix("")
        return {"md": base.with_suffix(".md"), "html": base.with_suffix(".html")}
    return {formato: base}


def main(argv: list[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    try:
        if args.exemplo and args.entrada:
            raise ValueError(
                "use --exemplo OU um arquivo de entrada, não os dois."
            )
        if not args.exemplo and not args.entrada:
            raise ValueError(
                "informe o arquivo JSON de achados ou use --exemplo "
                "para dados fictícios. Veja --help."
            )
        if args.formato == "ambos" and not args.saida:
            raise ValueError(
                "--formato ambos exige --saida (ex.: --saida relatorio "
                "gera relatorio.md e relatorio.html)."
            )
        relatorio = (
            dados_exemplo() if args.exemplo else carregar_entrada(args.entrada)
        )
        if args.titulo:
            relatorio["titulo"] = args.titulo.strip()
        if args.data:
            relatorio["data"] = _validar_data(args.data.strip())
    except (ValueError, OSError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 2

    geradores = {"md": gerar_markdown, "html": gerar_html}
    formatos = ["md", "html"] if args.formato == "ambos" else [args.formato]

    if not args.saida:
        print(geradores[formatos[0]](relatorio), end="")
        return 0

    try:
        caminhos = _caminhos_saida(args.saida, args.formato)
        for formato in formatos:
            caminho = caminhos[formato]
            if caminho.parent != Path(""):
                caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(geradores[formato](relatorio), encoding="utf-8")
    except OSError as erro:
        print(f"Erro ao gravar a saída: {erro}", file=sys.stderr)
        return 2

    resumo = _resumo(relatorio)
    contagem = ", ".join(
        f"{ROTULOS[nome].lower()}: {resumo['contagem'][nome]}"
        for nome in SEVERIDADES
        if resumo["contagem"][nome]
    )
    print(
        f"Relatório gerado: {resumo['total']} achado(s) ({contagem}); "
        f"score de risco {resumo['score']}/100 (nível {resumo['nivel']})."
    )
    for formato in formatos:
        print(f"Arquivo {formato}: {caminhos[formato]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
