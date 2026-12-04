"""Coluna A das abas do caçador: Peguei / Não quero seguem a obra pelo ID."""
import unittest
from unittest import mock

import cacador as c


class Aba:
    def __init__(self, id_, title, vals):
        self.id, self.title, self.vals = id_, title, [list(r) for r in vals]

    def get_all_values(self):
        return [list(r) for r in self.vals]

    def batch_clear(self, _):
        self.vals = self.vals[:1]

    def clear(self):
        self.vals = []

    def update(self, rows, cell, **_):
        self.vals = (self.vals[:1] if cell == "A2" else []) + [list(r) for r in rows]

    def update_note(self, *_):
        pass

    def get_values(self, _):
        return self.vals[:3]


class Planilha:
    def __init__(self, abas):
        self.abas, self.pedidos = abas, []

    def worksheets(self):
        return list(self.abas)

    def worksheet(self, title):
        import gspread
        for a in self.abas:
            if a.title == title:
                return a
        raise gspread.WorksheetNotFound(title)

    def add_worksheet(self, title, **_):
        self.abas.append(Aba(900 + len(self.abas), title, []))
        return self.abas[-1]

    def del_worksheet(self, ws):
        self.abas.remove(ws)

    def fetch_sheet_metadata(self, _):
        return {"sheets": [{"properties": {"sheetId": a.id}, "conditionalFormats": [{}]} for a in self.abas]}

    def batch_update(self, body):
        self.pedidos += body["requests"]


def linha(marca, obra, id_):
    return [marca, "", "7.0", obra, "", "", "", "", "", "", "", id_]


def obra(id_, nome, nota):
    return {"id": id_, "obra": nome, "nota": nota}


class MarcaTest(unittest.TestCase):
    def gravar(self, ss, abas):
        gc = mock.Mock()
        gc.open_by_key.return_value = ss
        with mock.patch.object(c, "PLANILHA_ARQ", mock.Mock(read_text=lambda **_: '{"id": "x"}')), \
                mock.patch("novas_obras._ensure_tab", lambda ss, titulo, *a, **k: ss.worksheet(titulo)), \
                mock.patch.object(c, "gravar_ranking_tipos", lambda ss, i: 777):
            c.gravar_planilha(abas, gc=gc)
        return {a.title: a.vals for a in ss.abas}

    def test_caixinha_antiga_vira_peguei_e_recusada_vai_para_o_fim(self):
        ss = Planilha([Aba(1, "Manhwa", [c.HEADER_OUT, linha("TRUE", "A", "1"), linha("FALSE", "B", "2"),
                                         linha("Não quero", "C", "3"), linha("", "D", "4")])])
        abas = {"Manhwa": [obra(3, "C", 9.0), obra(1, "A", 8.0), obra(2, "B", 7.0), obra(4, "D", 6.0)]}
        v = self.gravar(ss, abas)
        self.assertEqual([(r[0], r[-1]) for r in v["Manhwa"][1:]],
                         [("Peguei", "1"), ("", "2"), ("", "4"), ("Não quero", "3")])
        self.assertEqual([r[:2] for r in v["Recusadas"][1:]], [["3", "C"]])
        regra = next(p["setDataValidation"]["rule"] for p in ss.pedidos if "setDataValidation" in p)
        self.assertEqual([x["userEnteredValue"] for x in regra["condition"]["values"]], ["Peguei", "Não quero"])
        self.assertEqual(sum("deleteConditionalFormatRule" in p for p in ss.pedidos), 1)   # a regra antiga sai

    def test_recusa_continua_quando_a_obra_sai_e_volta(self):
        ss = Planilha([Aba(1, "Manhwa", [c.HEADER_OUT, linha("", "A", "1")]),
                       Aba(2, "Recusadas", [c.HEADER_RECUSADAS, ["9", "Z", "01/12/2026"]])])
        v = self.gravar(ss, {"Manhwa": [obra(1, "A", 8.0)]})
        self.assertEqual(v["Recusadas"][1:], [["9", "Z", "01/12/2026"]])
        v = self.gravar(ss, {"Manhwa": [obra(9, "Z", 9.5), obra(1, "A", 8.0)]})
        self.assertEqual([(r[0], r[-1]) for r in v["Manhwa"][1:]], [("", "1"), ("Não quero", "9")])
        self.assertEqual(v["Recusadas"][1:], [["9", "Z", "01/12/2026"]])

    def test_limpar_a_celula_desfaz_a_recusa(self):
        ss = Planilha([Aba(1, "Manhwa", [c.HEADER_OUT, linha("", "Z", "9")]),
                       Aba(2, "Recusadas", [c.HEADER_RECUSADAS, ["9", "Z", "01/12/2026"]])])
        v = self.gravar(ss, {"Manhwa": [obra(9, "Z", 9.5)]})
        self.assertEqual(v["Manhwa"][1][0], "")
        self.assertEqual(v["Recusadas"][1:], [])

    def test_peguei_da_caca_ao_vivo_continua_valendo(self):
        ss = Planilha([Aba(1, "Manhwa", [c.HEADER_OUT]),
                       Aba(5, "Caça ao vivo", [["Peguei", "Capa", "ID"], ["TRUE", "", "4"]])])
        v = self.gravar(ss, {"Manhwa": [obra(4, "D", 6.0)]})
        self.assertEqual(v["Manhwa"][1][0], "Peguei")


if __name__ == "__main__":
    unittest.main()
