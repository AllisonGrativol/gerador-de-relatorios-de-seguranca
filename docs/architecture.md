# Arquitetura — Gerador de Relatórios de Segurança

## Visão geral

Transforma achados de testes autorizados em relatório claro, com risco,
evidência e recomendação de correção. MVP funcional em um único arquivo
`src/main.py`, somente biblioteca padrão do Python 3.10+ (testado em
2026-12-17, 18 testes). Nenhuma rede: a ferramenta só lê o JSON de entrada e
escreve o relatório local.

## Componentes

- **Entrada e validação**: `validar_relatorio()` aceita um objeto
  (`titulo`, `alvo`, `autor`, `data`, `achados`) ou uma lista simples de
  achados. Cada achado exige `titulo`, `severidade`, `descricao` e
  `recomendacao`; `evidencia`, `alvo` e `categoria` são opcionais.
  `normalizar_severidade()` aceita com/sem acento e aliases comuns
  (`critico`, `medio`, `info`) e rejeita o resto listando as opções.
  Erros são `ValueError` com mensagem em português indicando o achado
  (nº) e o campo; a CLI devolve código 2 sem gerar relatório parcial.
- **Núcleo**: `ordenar_achados()` (severidade, depois título),
  `contagem_por_severidade()` e `score_risco()` — soma dos pesos
  (crítica=25, alta=15, média=8, baixa=3, informativa=1) limitada a 100,
  com `nivel_risco()` traduzindo para nenhum/baixo/moderado/alto/crítico.
  Régua simples e documentada, não uma métrica oficial.
- **Saída Markdown**: `gerar_markdown()` monta capa, resumo executivo,
  tabela de contagem, tabela de achados (com `|` escapado nas células),
  detalhe por achado e plano de correção priorizado.
- **Saída HTML**: `gerar_html()` gera página única autocontida (CSS embutido,
  zero recursos externos). Todo texto da entrada passa por `html.escape`,
  então HTML/JS vindo do JSON aparece como texto, nunca executa.
- **Exemplo**: `dados_exemplo()` traz 5 achados fictícios de
  `laboratorio.local` (score 35/100) para demonstração sem dados reais.
- **CLI**: `argparse` em português; `--exemplo`, `--formato md|html|ambos`,
  `--saida` (com `ambos`, é a base dos dois arquivos), `--titulo`, `--data`.
  Sem `--saida`, imprime um formato no terminal; `ambos` exige `--saida`.

## Fluxo

```text
achados.json (ou --exemplo) -> validação -> ordenação/contagem/score
                            -> Markdown e/ou HTML -> arquivo(s) ou terminal
```

## Limites

Não descobre nem valida achados; score é régua arbitrária documentada; sem
PDF/gráficos; não detecta segredos na evidência (redigir é de quem escreve);
sem controle de acesso ao relatório gerado. Ver "Limites honestos" no README.

## Princípios

- Menor fluxo completo, testável sem rede.
- Falhar com explicação clara, nunca gerar relatório pela metade.
- Nenhum dado sai da máquina; evidências devem estar redigidas.
