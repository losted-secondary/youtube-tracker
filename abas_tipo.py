"""Trackers separados por tipo de obra (dono, 06/12/2026): cada tipo tem a propria aba,
no mesmo formato da `todos` (mesmas 8 colunas), com a propria lista de canais.

Hoje: aba `mangá`. Canal so entra aqui se as THUMBS sao em preto e branco (no maximo um
detalhe de cor) -- regra do dono; quem inclui canal confere as thumbs olhando, nao pelo
nome. Canal de "manga dub" (videos de 20-30 min) nao entra.

Roda 1x por hora (varredura completa) ou quando a aba ainda esta vazia. Custo: 1 unidade
de cota por canal + 1 a cada 50 videos; o nome da obra custa ate 2 unidades por video NOVO.
As funcoes de formato/obra vem do proprio `main` (parametro `m`), pra aba ficar identica.
"""
import re
from datetime import timedelta

import gspread
from googleapiclient.errors import HttpError

import confirmacao
from comick import fill_names

# titulo da aba -> {nome do canal: id do canal (UC...)}
ABAS = {
    "mangá": {
        "Isekai Hero": "UCf0Mvvww-mjvuq8Zlf2KvWw",
        "Shiny Manga": "UClg-DE63zY8ejky3ITIVfTw",
        "Luke Mangas": "UCk3bqg9_tPB_Ub9KfIRem4Q",
        "knight manga recap": "UC_pgbFWtQW9H2X5-51rmZ4w",
        "Gino Manga": "UCR_AqmUeOuZH2QQpieeMV-g",
        "Manga Recap Senpai": "UCMxyxDuhED2DNizVFDahhuQ",
        "Manga Bold": "UCDKqi3QbmcfORj1z6VEeOdw",
        "Manga Tyrant": "UCP5UjQZiZSw9EmJTe0KOTwg",
    },
}
BACKFILL_DAYS = 60       # na primeira carga, ate onde voltar em cada canal
MIN_SEGUNDOS = 300       # Shorts e teasers ficam de fora
COMICK_MAX_LOOKUPS = 15
MAX_NOVOS = 60           # por rodada: o nome da obra custa ate 2 unidades de cota por video


def segundos(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    h, mi, s = (int(x) if x else 0 for x in m.groups())
    return h * 3600 + mi * 60 + s


def linhas_com_dado(rows):
    """Tira as linhas do fim que so tem a caixinha da coluna A: a API devolve checkbox vazio
    como FALSE, e contar essas linhas jogaria os videos novos para o fim da grade."""
    fim = len(rows)
    while fim > 1 and not any(c.strip() for c in rows[fim - 1][1:]):
        fim -= 1
    return rows[:fim]


def coletar(yt, canais, conhecidos, cutoff):
    """-> [{"id", "channel", "published"}] dos videos dos canais que ainda nao estao na aba,
    publicados depois de `cutoff`. So pagina adiante se a pagina inteira era novidade."""
    from datetime import datetime
    novos = []
    for nome, canal_id in canais.items():
        token = None
        while True:
            try:
                r = yt.playlistItems().list(part="snippet,contentDetails", playlistId="UU" + canal_id[2:],
                                            maxResults=50, pageToken=token).execute()
            except HttpError as e:
                print(f"[abas_tipo] erro em {nome}: {e}")
                break
            itens, n_novos, parar = r.get("items", []), 0, False
            for it in itens:
                pub_str = it["contentDetails"].get("videoPublishedAt")
                if not pub_str:
                    continue
                pub = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                if pub < cutoff:
                    parar = True
                    break
                vid = it["contentDetails"]["videoId"]
                if vid in conhecidos:
                    continue
                conhecidos.add(vid)
                novos.append({"id": vid, "published": pub,
                              "channel": it["snippet"].get("videoOwnerChannelTitle") or nome})
                n_novos += 1
            token = r.get("nextPageToken")
            if parar or n_novos < len(itens) or not token:
                break
    return novos


def _sync_aba(yt, spreadsheet, titulo, canais, now_utc, full_sweep, m):
    try:
        ws = spreadsheet.worksheet(titulo)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=titulo, rows=2, cols=m.NCOLS, index=1)
    rows = ws.get_all_values()
    if not rows or rows[0] != m.HEADER:
        ws.update([m.HEADER], "A1:H1")
        rows = ws.get_all_values()
    rows = linhas_com_dado(rows)
    if not (full_sweep or len(rows) <= 1):
        return 0
    m.setup_formatting(spreadsheet, ws)

    linha_de = {}
    for i, row in enumerate(rows[1:], start=2):
        vid = m.extract_video_id(row[6]) if len(row) >= 7 else None
        if vid:
            linha_de[vid] = i
    novos = coletar(yt, canais, set(linha_de), now_utc - timedelta(days=BACKFILL_DAYS))

    stats = {}
    for lote in m.chunk([v["id"] for v in novos] + list(linha_de), 50):
        r = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(lote)).execute()
        for it in r["items"]:
            stats[it["id"]] = {"views": int(it["statistics"].get("viewCount", 0)),
                               "iso": it["contentDetails"]["duration"],
                               "description": it["snippet"].get("description", ""),
                               "channelId": it["snippet"].get("channelId")}

    novos = [v for v in novos if segundos(stats.get(v["id"], {}).get("iso")) >= MIN_SEGUNDOS]
    novos = sorted(novos, key=lambda v: v["published"], reverse=True)[:MAX_NOVOS]   # o resto entra na proxima hora
    linhas, fontes = [], []
    for v in novos:
        s = stats[v["id"]]
        obra, fonte = m.extract_obra_fonte(yt, v["id"], s["channelId"], s["description"])
        fontes.append(fonte)
        linhas.append([False, obra or "", v["channel"], v["published"].astimezone(m.BRT).strftime(m.DATE_FMT),
                       s["views"], m.duration_fraction(s["iso"]), f"https://youtu.be/{v['id']}", ""])
    if linhas:
        primeira = len(rows) + 1                 # posicao explicita: nao depende de onde o append cairia
        falta = primeira + len(linhas) - 1 - ws.row_count
        if falta > 0:
            ws.add_rows(falta)
        ws.update(linhas, f"A{primeira}", value_input_option="USER_ENTERED")
        confirmacao.mark(spreadsheet, ws, [(primeira + k, f) for k, f in enumerate(fontes) if f])

    views = [{"range": f"E{n}", "values": [[stats[vid]["views"]]]} for vid, n in linha_de.items() if vid in stats]
    if views:
        ws.batch_update(views)
    fill_names(ws, rows + [[str(c) for c in l] for l in linhas], max_lookups=COMICK_MAX_LOOKUPS)
    total = len(rows) + len(linhas)
    m.ensure_filter_covers_data(spreadsheet, ws, total)
    if linhas:
        m.sort_by_filter_order(spreadsheet, ws, total)
    return len(linhas)


def sync(yt, spreadsheet, now_utc, full_sweep, m):
    """`m` = o modulo main (formato, datas e nome da obra iguais aos da `todos`). Erro numa
    aba nao derruba as outras nem o sync principal."""
    for titulo, canais in ABAS.items():
        try:
            n = _sync_aba(yt, spreadsheet, titulo, canais, now_utc, full_sweep, m)
            print(f"[abas_tipo] {titulo}: {n} videos novos")
        except Exception as e:
            print(f"[abas_tipo] ERRO em {titulo}: {e}")
