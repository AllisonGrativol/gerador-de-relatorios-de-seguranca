# Gerador de Relatórios de Segurança

![Gerador de Relatórios de Segurança](assets/banner.svg)

<p align="center"><img src="assets/logo.svg" alt="Logotipo Gerador de Relatórios de Segurança" width="120"></p>

Transforma achados de testes autorizados em relatório claro, com risco, evidência e recomendação de correção — em **Markdown** e/ou **HTML autocontido**, 100% local e sem rede.

> **Status:** MVP funcional testado em 2026-12-17 — CLI em Python (só biblioteca padrão), 18 testes automatizados passando e modo `--exemplo` com achados fictícios gerando `relatorio.md` + `relatorio.html`.

## ⚠️ Uso ético e autorizado (leia antes)

Esta é uma ferramenta **educacional e defensiva** de cibersegurança. Relate somente achados de **sistemas seus, de laboratório local ou de alvos com autorização expressa e escopo documentado**. Ela não testa, não explora e não acessa sistema nenhum: só organiza, em formato de relatório, os achados que você já registrou de um trabalho autorizado.

Cuidados com o conteúdo: **nunca coloque senhas, tokens ou dados pessoais reais nas evidências** — use trechos redigidos/mascarados (ex.: `sessao=<redigido>`). O relatório gerado pode circular; trate-o como documento sensível e guarde-o em local seguro.

## O que ela faz

- Lê um **JSON de achados** (formato documentado abaixo) e valida cada campo, com erros claros em português indicando o achado e o campo com problema.
- Gera relatório com **capa** (título, alvo autorizado, data, autor), **resumo executivo**, **contagem por severidade** e **score de risco** de 0 a 100.
- **Tabela de achados ordenada** da maior para a menor severidade, **detalhe de cada achado** (descrição, evidência redigida, recomendação) e **plano de correção priorizado** na mesma ordem.
- Saída em **Markdown** (`--formato md`), **HTML autocontido** (`--formato html`, CSS embutido, nenhum recurso externo, todo texto da entrada escapado) ou **ambos**.
- Modo **`--exemplo`**: 5 achados 100% fictícios de um laboratório imaginário, para estudar e demonstrar sem dados reais.
- Severidades aceitas: `critica`, `alta`, `media`, `baixa`, `informativa` (com ou sem acento). Score = soma dos pesos (crítica=25, alta=15, média=8, baixa=3, informativa=1), limitada a 100 — uma régua simples e transparente, não uma métrica oficial.

## Instalação

Requer apenas **Python 3.10+** — nenhuma dependência externa, nada para instalar com pip.

```bash
git clone https://github.com/AllisonGrativol/gerador-de-relatorios-de-seguranca.git
cd gerador-de-relatorios-de-seguranca
python3 src/main.py --help
```

## Uso

### 1. Exemplo fictício (sem dados reais, sem rede)

```bash
python3 src/main.py --exemplo --formato ambos --saida relatorio --data 2026-12-17
```

Saída real (executada em 2026-12-17):

```text
Relatório gerado: 5 achado(s) (alta: 1, média: 2, baixa: 1, informativa: 1); score de risco 35/100 (nível moderado).
Arquivo md: relatorio.md
Arquivo html: relatorio.html
```

Início do `relatorio.md` gerado:

```markdown
# Relatório de Segurança — Laboratório (exemplo fictício)

- **Alvo autorizado:** laboratorio.local (fictício)
- **Data:** 2026-12-17
- **Autor:** Equipe de estudos

## Resumo executivo

Foram registrados **5 achado(s)** no alvo autorizado `laboratorio.local (fictício)`. O score de risco é **35/100** (nível **moderado**), calculado pela soma dos pesos das severidades (crítica=25, alta=15, média=8, baixa=3, informativa=1), limitada a 100.

| Severidade | Quantidade |
| --- | ---: |
| Crítica | 0 |
| Alta | 1 |
| Média | 2 |
| Baixa | 1 |
| Informativa | 1 |
```

Sem `--saida`, o relatório (um formato por vez) é impresso no terminal: `python3 src/main.py --exemplo`.

### 2. Seus achados autorizados (JSON de entrada)

Crie um arquivo como `achados.json` — campos obrigatórios de cada achado: `titulo`, `severidade`, `descricao`, `recomendacao`; opcionais: `evidencia` (redigida!), `alvo`, `categoria`. No topo, `titulo`, `alvo`, `autor` e `data` são opcionais. Também é aceita uma lista simples de achados, sem o objeto do topo.

```json
{
  "titulo": "Relatório de Segurança — Meu laboratório",
  "alvo": "laboratorio.local",
  "autor": "Equipe interna",
  "data": "2026-12-17",
  "achados": [
    {
      "titulo": "Cabeçalho HSTS ausente",
      "severidade": "media",
      "categoria": "Configuração web",
      "descricao": "As respostas HTTPS não incluem Strict-Transport-Security.",
      "evidencia": "Resposta 200 sem o cabeçalho (captura redigida).",
      "recomendacao": "Adicionar Strict-Transport-Security com max-age adequado."
    }
  ]
}
```

```bash
python3 src/main.py achados.json --formato ambos --saida relatorio
# gera relatorio.md e relatorio.html; --titulo e --data sobrescrevem o JSON
python3 src/main.py achados.json --formato html --saida relatorio.html
```

Entrada inválida falha com explicação, sem gerar relatório pela metade — por exemplo, severidade desconhecida, campo obrigatório faltando ou JSON malformado retornam código de saída 2 e a mensagem diz o achado e o campo.

## Testes

18 testes com `unittest` (biblioteca padrão), **sem rede**: validação e erros, contagem/score/ordenação, seções do Markdown, escape de HTML (um título com `<script>` vira texto) e HTML sem recursos externos, além da CLI de ponta a ponta com o modo `--exemplo`:

```bash
python3 -m unittest discover -s tests -v
# Ran 18 tests ... OK
```

## Limites honestos

- Ela **organiza** achados que você registrou — não descobre vulnerabilidades, não valida se um achado é real e não substitui a revisão de quem testou.
- O score é uma **régua simples e arbitrária** (pesos fixos por severidade), útil para comparar relatórios do mesmo processo, não um padrão como CVSS.
- Não há exportação para PDF nem gráficos; o HTML é uma página única e simples (dá para imprimir/salvar em PDF pelo navegador).
- Evidência é texto livre: a ferramenta não detecta segredos vazados no seu JSON — **redigir é responsabilidade de quem escreve o achado**.
- Sem controle de acesso ou assinatura do relatório: quem tem o arquivo, lê o arquivo.

## Estrutura

```text
.
├── assets/banner.svg
├── docs/architecture.md
├── src/main.py          # CLI completa (biblioteca padrão)
├── tests/test_main.py   # 18 testes, sem rede
├── PROMPT-MUSE.md
├── .gitignore
├── LICENSE
└── README.md
```

## Roadmap

- [x] Definir o menor caso de uso funcional
- [x] Implementar o núcleo com testes
- [x] Adicionar exemplo reproduzível de uso (modo `--exemplo`)
- [x] Revisar segurança, privacidade e limites (escape de HTML, evidência redigida)
- [ ] Aviso automático quando a evidência parecer conter um segredo
- [ ] Gráfico simples de severidades no HTML (SVG embutido, sem rede)

## PROMPT PARA COLOCAR NO MUSE

Copie o texto abaixo e cole no Muse para ele instalar, implementar, testar e deixar esta ferramenta funcionando no seu computador:

```text
Muse, instale e deixe funcionando neste computador a ferramenta Gerador de Relatórios de Segurança.

Repositório: https://github.com/AllisonGrativol/gerador-de-relatorios-de-seguranca
O que ela é: Transforma achados de testes autorizados em relatório claro, com risco, evidência e recomendação de correção.
Topics do projeto: python, cybersecurity, reporting, pentest, educacao

Faça tudo, nesta ordem, sem pular etapa:

1. ANALISE O REPOSITÓRIO INTEIRO antes de programar: README.md, docs/architecture.md, descrição, topics e estrutura de pastas. Entenda qual é a ferramenta, para quem ela serve e qual é o menor funcionamento real e útil dela. Se algo estiver ambíguo, escolha a opção mais simples e segura e me diga o que escolheu.

2. IMPLEMENTE O CÓDIGO COMPLETO E FUNCIONAL dentro de src/, certinho e organizado: ponto de entrada claro (ex.: src/main.py ou CLI equivalente), código limpo e comentado em português onde ajudar, mensagens de erro claras, sem senha/token/dado pessoal no código, e requirements.txt ou pyproject.toml quando houver dependências (prefira biblioteca padrão e ferramentas gratuitas). Nada de código de mentira, função vazia ou "TODO" no caminho principal.

3. CRIE TESTES em tests/ cobrindo o caminho principal e os erros mais comuns, e RODE os testes até todos passarem. Se um teste falhar, corrija o código, não o teste só para passar.

4. INSTALE A FERRAMENTA NESTE COMPUTADOR: baixe/clone o repositório, instale as dependências, configure o que for preciso e deixe um comando ou atalho pronto para eu usar. Peça minha confirmação antes de instalar algo fora da pasta do projeto ou que peça permissão de administrador, e não apague meus arquivos.

5. DOCUMENTE INSTALAÇÃO E USO passo a passo no README, em português brasileiro simples, com exemplos reais de comando (entrada e saída esperada), para qualquer pessoa saber utilizar a ferramenta certinho sem precisar adivinhar nada. Atualize o README somente com o que foi realmente implementado e testado — nunca apresente como pronto algo que não funciona.

6. ORGANIZE AS IMAGENS: mantenha o banner em assets/banner.svg referenciado no topo do README e, quando fizer sentido, adicione diagrama ou imagem de exemplo em assets/ explicando o fluxo da ferramenta. Deixe a estrutura profissional: README, PROMPT-MUSE.md, docs/architecture.md, LICENSE, .gitignore, src/, tests/ e assets/.

SEGURANÇA E ÉTICA: esta é uma ferramenta educacional/defensiva. Ela só pode ser usada em sistemas próprios, laboratório local ou alvos com autorização expressa e escopo documentado. Não implemente função para invadir, danificar, roubar dados ou burlar proteção de terceiros; inclua esse aviso no README e, quando fizer sentido, uma confirmação de autorização antes de executar.

7. VERIFIQUE EXECUTANDO DE VERDADE: rode a ferramenta com um exemplo real, mostre a saída, rode os testes de novo e só considere pronto quando funcionar. No final, me entregue um resumo curto: o que a ferramenta faz, onde ficou instalada, o comando para usar, o que foi testado e passou, e como desinstalar se eu quiser.

Meta: sair de repositório só organizado para ferramenta nota 10 — funcionando, testada, documentada e bonita.

AUTONOMIA TOTAL (prompt único): este é um super prompt de ponta a ponta — eu mando uma vez só e você faz tudo lá dentro, sem eu precisar mandar vários comandos depois. Não pare no meio, não faça perguntas desnecessárias e decida sozinho todos os detalhes razoáveis (estrutura, nomes de arquivos, biblioteca gratuita, formato de saída). Só pare e me pergunte se houver bloqueio real de permissão/segurança ou uma decisão que só eu posso tomar. Se uma etapa falhar, tente outra forma segura antes de desistir, e continue até a ferramenta estar funcionando e testada.
```

## Licença

MIT. Consulte `LICENSE`.
