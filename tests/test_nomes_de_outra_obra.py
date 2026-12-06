"""Erro de 06/12/2026: o vídeo do Tobs de "The Delivery Man from Martial World" ganhou os nomes
alternativos da obra adulta "The Delivery Man" (título mais curto aceito como a mesma obra) e
virou prova dela na aba Adulto. Estes testes falham se isso voltar."""
from datetime import datetime, timezone
import unittest

import comick

ADULTA = {"title": "The Delivery Man", "md_titles": [{"title": "Special Delivery", "lang": "en"}]}
CERTA = {"title": "The Delivery Man From Murim", "md_titles": [{"title": "The Delivery Man from Martial World", "lang": "en"}]}


class BestMatch(unittest.TestCase):
    def test_titulo_mais_curto_nao_e_a_mesma_obra(self):
        self.assertIsNone(comick.best_match("The Delivery Man from Martial World", [ADULTA]))

    def test_obra_certa_continua_casando(self):
        self.assertIs(comick.best_match("The Delivery Man from Martial World", [ADULTA, CERTA]), CERTA)

    def test_nome_digitado_truncado_continua_casando(self):
        item = {"title": "Regressor's Tale of Cultivation", "md_titles": []}
        self.assertIs(comick.best_match("Regressor's Tale of Cultivatio", [item]), item)


class NomesSuspeitos(unittest.TestCase):
    def test_acusa_nomes_de_outra_obra(self):
        self.assertTrue(comick.nomes_suspeitos("The Delivery Man from Martial World", "The Delivery Man | Special Delivery"))
        self.assertTrue(comick.nomes_suspeitos("The Frontier Count's 10th-Class Outcast", "The Frontier"))

    def test_nao_acusa_nomes_legitimos(self):
        for obra, cell in [
            ("Divine Delivery", "Divine Delivery | Sindeul ui Baedal-gisa"),
            ("The Lone Spellcaster / Solo Spell Caster", "The Lone Spellcaster | Solo Spell Caster"),
            ("My Dragon System 1~265", "My Dragon System | My Vampire System: A Dragon's Revenge"),
            ("Nationwide Escape: My Items Can Level Up", "Nationwide Escape | All People Fled the Famine"),
            ("Leveling Beyond the Max or Maxed Out Leveling", "Leveling Beyond the Max | Maxed Out Leveling"),
            ("Qualquer Obra", ""), ("Qualquer Obra", "não encontrado"),
        ]:
            self.assertFalse(comick.nomes_suspeitos(obra, cell), obra)


if __name__ == "__main__":
    unittest.main()
