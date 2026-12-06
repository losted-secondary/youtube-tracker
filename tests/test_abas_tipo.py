from datetime import datetime, timezone
import sys
import types
import unittest

for nome in ("googleapiclient", "googleapiclient.errors", "gspread"):
    if nome not in sys.modules:
        try:
            __import__(nome)
        except ImportError:
            sys.modules[nome] = types.ModuleType(nome)
if not hasattr(sys.modules["googleapiclient.errors"], "HttpError"):
    sys.modules["googleapiclient.errors"].HttpError = type("HttpError", (Exception,), {})
if not hasattr(sys.modules["gspread"], "WorksheetNotFound"):
    sys.modules["gspread"].WorksheetNotFound = type("WorksheetNotFound", (Exception,), {})

import abas_tipo

CUTOFF = datetime(2026, 10, 1, tzinfo=timezone.utc)


def item(vid, quando, canal="Canal"):
    return {"contentDetails": {"videoId": vid, "videoPublishedAt": quando},
            "snippet": {"videoOwnerChannelTitle": canal}}


class FakeYoutube:
    def __init__(self, paginas):
        self.paginas, self.chamadas = paginas, []

    def playlistItems(self):
        return self

    def list(self, **kw):
        self.chamadas.append(kw)
        self._kw = kw
        return self

    def execute(self):
        return self.paginas[(self._kw["playlistId"], self._kw.get("pageToken"))]


class Coletar(unittest.TestCase):
    def test_so_video_novo_e_dentro_do_prazo(self):
        yt = FakeYoutube({("UUabc", None): {"items": [
            item("novo1", "2026-12-01T10:00:00Z"), item("jatem", "2026-11-20T10:00:00Z"),
            item("velho", "2026-09-01T10:00:00Z")]}})
        r = abas_tipo.coletar(yt, {"Canal": "UCabc"}, {"jatem"}, CUTOFF)
        self.assertEqual([v["id"] for v in r], ["novo1"])
        self.assertEqual(yt.chamadas[0]["playlistId"], "UUabc")

    def test_pagina_inteira_nova_busca_a_proxima(self):
        yt = FakeYoutube({
            ("UUabc", None): {"items": [item("a", "2026-12-02T10:00:00Z")], "nextPageToken": "p2"},
            ("UUabc", "p2"): {"items": [item("b", "2026-12-01T10:00:00Z"), item("c", "2026-09-01T10:00:00Z")]}})
        r = abas_tipo.coletar(yt, {"Canal": "UCabc"}, set(), CUTOFF)
        self.assertEqual([v["id"] for v in r], ["a", "b"])

    def test_duracao(self):
        self.assertEqual(abas_tipo.segundos("PT1H2M3S"), 3723)
        self.assertEqual(abas_tipo.segundos("PT45S"), 45)
        self.assertLess(abas_tipo.segundos("PT45S"), abas_tipo.MIN_SEGUNDOS)


class LinhasComDado(unittest.TestCase):
    def test_caixinhas_vazias_do_fim_nao_contam(self):
        cab = ["quero_postar", "obra", "canal", "data_postado", "viewers", "duracao", "link", "nomes_variantes"]
        cheia = ["FALSE", "", "Canal", "01/12/2026 10:00", "5", "01:00:00", "https://youtu.be/abcdefghijk", ""]
        vazia = ["FALSE", "", "", "", "", "", "", ""]
        self.assertEqual(abas_tipo.linhas_com_dado([cab, cheia, vazia, vazia]), [cab, cheia])
        self.assertEqual(abas_tipo.linhas_com_dado([cab, vazia]), [cab])
        self.assertEqual(abas_tipo.linhas_com_dado([cab]), [cab])


class Config(unittest.TestCase):
    # correcao do dono (06/12/2026): canal de thumb colorida ou de manga dub nao e canal de manga.
    FORA_DO_MANGA = {
        "UC-mw-JVO0_9w65CHkyqDSRA": "Akane Recap the 3rd (anime colorido)",
        "UCpkE1JCWP1q3gIcO0gkONMA": "OtherWorld Toons (colorido)",
        "UCLZl9M3zsIYCWx3M0FU1eGg": "Evergarden Manhwa (colorido)",
        "UC1WJTlpmagb5G_Ll6MRiPHA": "Summary Manhwa (colorido)",
        "UCwGsyfyUH2S3uiTV5vES-dw": "Uta's RomCom Manga Dubs (manga dub)",
        "UCuHA9fYQn63yCN-UZ0Q2Ybg": "Akatsuki's RomCom Mangas (manga dub)",
        "UCG0bIjs1DXYKvaCO4t6irAQ": "Kanon's RomCom Mangas (manga dub)",
        "UCidRYNwN-N-16NzqFtJBjzw": "Sarubedo RomCom Mangas (manga dub)",
    }

    def test_canais_recusados_nao_voltam_para_a_aba_manga(self):
        dentro = set(abas_tipo.ABAS["mangá"].values())
        for canal_id, nome in self.FORA_DO_MANGA.items():
            self.assertNotIn(canal_id, dentro, nome)

    def test_ids_bem_formados_e_sem_repeticao(self):
        for titulo, canais in abas_tipo.ABAS.items():
            ids = list(canais.values())
            self.assertEqual(len(ids), len(set(ids)), titulo)
            for i in ids:
                self.assertRegex(i, r"^UC[A-Za-z0-9_-]{22}$")


if __name__ == "__main__":
    unittest.main()
