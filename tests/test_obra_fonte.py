"""Regressões da resolução de títulos, sem iniciar o sync ou acessar serviços."""
import ast
from pathlib import Path
import re
import unicodedata
import unittest
from unittest.mock import Mock


class ObraFonteTest(unittest.TestCase):
    def setUp(self):
        # Carrega só o parser/resolvedor para não importar o coletor e seus clientes.
        path = Path(__file__).resolve().parents[1] / "main.py"
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        nodes = [
            node
            for node in tree.body
            if (
                isinstance(node, ast.Assign)
                and any(
                    isinstance(target, ast.Name) and target.id.startswith("OBRA_")
                    for target in node.targets
                )
            )
            or (
                isinstance(node, ast.FunctionDef)
                and node.name in ("extract_obra_from_text", "extract_obra_fonte")
            )
        ]
        self.fetch = Mock(return_value=None)
        self.scope = {"re": re, "unicodedata": unicodedata, "fetch_owner_comment": self.fetch}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), self.scope)
        self.resolve = self.scope["extract_obra_fonte"]

    def test_frase_da_saber_nao_confirma_obra(self):
        description = "Chapters covered: 1-65\nName: At the start of the video"
        self.assertEqual(self.resolve(None, "P9RHx94Ny4k", "saber", description), (None, None))
        self.fetch.assert_called_once_with(None, "P9RHx94Ny4k", "saber")

    def test_frase_na_descricao_mantem_fallback_do_autor(self):
        self.fetch.return_value = "Manhwa name: Dungeon Odyssey"
        self.assertEqual(
            self.resolve(None, "P9RHx94Ny4k", "saber", "Name: At the beginning of this video."),
            ("Dungeon Odyssey", "nome em comentário do próprio canal"),
        )

    def test_rejeita_indicativos_apenas_quando_ocupam_o_campo_inteiro(self):
        parse = self.scope["extract_obra_from_text"]
        self.assertIsNone(parse("Title: At the end of the recap!"))
        self.assertEqual(parse("Title: The Beginning After the End"), "The Beginning After the End")
        self.assertEqual(parse("Title: The Video Game"), "The Video Game")
