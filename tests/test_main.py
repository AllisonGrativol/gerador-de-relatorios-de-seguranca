"""Testes do Gerador de Relatórios de Segurança — sem rede, dados fictícios."""

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

CAMINHO = Path(__file__).resolve().parents[1] / "src" / "main.py"
spec = importlib.util.spec_from_file_location("relatorios_main", CAMINHO)
main_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(main_mod)


def achado(titulo="Achado fictício", severidade="media", **extra):
    base = {
        "titulo": titulo,
        "severidade": severidade,
        "descricao": "Descrição fictícia do problema.",
        "recomendacao": "Corrigir a configuração e retestar.",
    }
    base.update(extra)
    return base


class TestValidacao(unittest.TestCase):
    def test_severidade_com_acento_e_alias(self):
        self.assertEqual(main_mod.normalizar_severidade("Crítica"), "critica")
        self.assertEqual(main_mod.normalizar_severidade(" MÉDIO "), "media")
        self.assertEqual(main_mod.normalizar_severidade("info"), "informativa")

    def test_severidade_invalida_lista_opcoes(self):
        with self.assertRaises(ValueError) as ctx:
            main_mod.normalizar_severidade("urgentissima")
        self.assertIn("critica", str(ctx.exception))

    def test_aceita_objeto_e_lista_simples(self):
        objeto = main_mod.validar_relatorio(
            {"alvo": "laboratorio.local", "achados": [achado()]}
        )
        self.assertEqual(objeto["achados"][0]["alvo"], "laboratorio.local")
        lista = main_mod.validar_relatorio([achado()])
        self.assertEqual(len(lista["achados"]), 1)
        self.assertEqual(lista["titulo"], "Relatório de Segurança")

    def test_campo_obrigatorio_ausente(self):
        ruim = achado()
        del ruim["recomendacao"]
        with self.assertRaises(ValueError) as ctx:
            main_mod.validar_relatorio({"achados": [ruim]})
        self.assertIn("recomendacao", str(ctx.exception))
        self.assertIn("nº 1", str(ctx.exception))

    def test_achados_vazio_ou_entrada_errada(self):
        for ruim in [{"achados": []}, {"sem_achados": 1}, "texto", 42, []]:
            with self.assertRaises(ValueError):
                main_mod.validar_relatorio(ruim)

    def test_data_invalida(self):
        with self.assertRaises(ValueError):
            main_mod.validar_relatorio(
                {"data": "17/12/2026", "achados": [achado()]}
            )


class TestScoreEOrdem(unittest.TestCase):
    def test_contagem_score_e_nivel(self):
        relatorio = main_mod.validar_relatorio(
            {
                "achados": [
                    achado("A", "alta"),
                    achado("B", "media"),
                    achado("C", "media"),
                    achado("D", "baixa"),
                    achado("E", "informativa"),
                ]
            }
        )
        contagem = main_mod.contagem_por_severidade(relatorio["achados"])
        self.assertEqual(
            contagem,
            {"critica": 0, "alta": 1, "media": 2, "baixa": 1, "informativa": 1},
        )
        # 15 + 8 + 8 + 3 + 1 = 35
        self.assertEqual(main_mod.score_risco(relatorio["achados"]), 35)
        self.assertEqual(main_mod.nivel_risco(35), "moderado")
        self.assertEqual(main_mod.nivel_risco(0), "nenhum")
        self.assertEqual(main_mod.nivel_risco(90), "crítico")

    def test_score_limitado_a_100(self):
        achados = main_mod.validar_relatorio(
            {"achados": [achado(f"A{i}", "critica") for i in range(6)]}
        )["achados"]
        self.assertEqual(main_mod.score_risco(achados), 100)

    def test_ordenacao_por_severidade(self):
        relatorio = main_mod.validar_relatorio(
            {
                "achados": [
                    achado("Baixo", "baixa"),
                    achado("Crítico", "critica"),
                    achado("Médio", "media"),
                ]
            }
        )
        ordenados = main_mod.ordenar_achados(relatorio["achados"])
        self.assertEqual(
            [a["titulo"] for a in ordenados], ["Crítico", "Médio", "Baixo"]
        )


class TestFormatos(unittest.TestCase):
    def relatorio(self):
        return main_mod.validar_relatorio(
            {
                "titulo": "Relatório <script>alert(1)</script>",
                "alvo": "laboratorio.local",
                "data": "2026-12-17",
                "achados": [
                    achado(
                        "Título com | barra",
                        "alta",
                        evidencia="trecho <b>redigido</b>",
                    )
                ],
            }
        )

    def test_markdown_tem_todas_as_secoes(self):
        md = main_mod.gerar_markdown(self.relatorio())
        for trecho in [
            "## Resumo executivo",
            "15/100",
            "## Achados (do mais grave para o menos grave)",
            "## Detalhe dos achados",
            "## Plano de correção priorizado",
            "Título com \\| barra",  # barra escapada na tabela
            "autorização expressa",
        ]:
            self.assertIn(trecho, md)

    def test_html_escapa_e_e_autocontido(self):
        pagina = main_mod.gerar_html(self.relatorio())
        self.assertIn("&lt;script&gt;", pagina)
        self.assertNotIn("<script>alert", pagina)
        self.assertIn("&lt;b&gt;redigido&lt;/b&gt;", pagina)
        # Autocontido: nenhum recurso externo.
        self.assertNotIn("http://", pagina)
        self.assertNotIn("https://", pagina)
        self.assertNotIn("<link", pagina)
        self.assertIn("<style>", pagina)


class TestCli(unittest.TestCase):
    def rodar(self, argv):
        saida, erros = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erros):
            codigo = main_mod.main(argv)
        return codigo, saida.getvalue(), erros.getvalue()

    def test_exemplo_gera_md_e_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "relatorio"
            codigo, saida, _ = self.rodar(
                ["--exemplo", "--formato", "ambos", "--saida", str(base),
                 "--data", "2026-12-17"]
            )
            self.assertEqual(codigo, 0)
            self.assertIn("5 achado(s)", saida)
            self.assertIn("35/100", saida)
            md = base.with_suffix(".md").read_text(encoding="utf-8")
            pagina = base.with_suffix(".html").read_text(encoding="utf-8")
            self.assertIn("laboratorio.local (fictício)", md)
            self.assertIn("2026-12-17", md)
            self.assertIn("Plano de correção priorizado", pagina)

    def test_entrada_json_e_saida_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            entrada = Path(tmp) / "achados.json"
            entrada.write_text(
                json.dumps(
                    {"alvo": "meu-laboratorio.local",
                     "achados": [achado("Um", "baixa")]},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            destino = Path(tmp) / "saida.md"
            codigo, saida, _ = self.rodar(
                [str(entrada), "--saida", str(destino)]
            )
            self.assertEqual(codigo, 0)
            self.assertIn("Arquivo md:", saida)
            self.assertIn("meu-laboratorio.local",
                          destino.read_text(encoding="utf-8"))

    def test_sem_entrada_e_sem_exemplo_e_erro(self):
        codigo, _, erros = self.rodar([])
        self.assertEqual(codigo, 2)
        self.assertIn("--exemplo", erros)

    def test_exemplo_com_entrada_e_erro(self):
        codigo, _, erros = self.rodar(["--exemplo", "achados.json"])
        self.assertEqual(codigo, 2)
        self.assertIn("não os dois", erros)

    def test_ambos_sem_saida_e_erro(self):
        codigo, _, erros = self.rodar(["--exemplo", "--formato", "ambos"])
        self.assertEqual(codigo, 2)
        self.assertIn("--saida", erros)

    def test_json_invalido_e_arquivo_ausente(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruim = Path(tmp) / "ruim.json"
            ruim.write_text("{ nao e json", encoding="utf-8")
            codigo, _, erros = self.rodar([str(ruim)])
            self.assertEqual(codigo, 2)
            self.assertIn("JSON inválido", erros)
            codigo, _, erros = self.rodar([str(Path(tmp) / "nao-existe.json")])
            self.assertEqual(codigo, 2)
            self.assertIn("Erro:", erros)

    def test_help_em_portugues_com_aviso_etico(self):
        texto = main_mod.criar_parser().format_help()
        self.assertIn("USO ÉTICO", texto)
        self.assertIn("--exemplo", texto)


if __name__ == "__main__":
    unittest.main()
