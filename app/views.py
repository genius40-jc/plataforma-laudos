"""Telas HTML simples (server-side, sem framework JS). Escopo mínimo da demo:
técnico (busca/fila/detalhe+QR), médica (fila + laudar) e paciente (link/QR).
"""
from datetime import datetime
from html import escape

ROTULO = {"aguardando_laudo": "Aguardando laudo", "encaminhado": "Encaminhado para laudo",
          "laudado": "Laudado"}
COR = {"aguardando_laudo": "#b45309", "encaminhado": "#1d4ed8", "laudado": "#15803d"}

CSS = """
* { box-sizing: border-box; }
body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f4f4f5; color: #18181b; }
header { background: #1e3a5f; color: #fff; padding: 12px 16px; }
header h1 { font-size: 17px; margin: 0; }
header p { margin: 2px 0 0; font-size: 12px; opacity: .85; }
nav { background: #24466e; padding: 8px 16px; }
nav a { color: #dbeafe; margin-right: 16px; text-decoration: none; font-size: 14px; }
main { max-width: 720px; margin: 0 auto; padding: 16px; }
.card { background: #fff; border-radius: 10px; padding: 14px 16px; margin-bottom: 12px;
        box-shadow: 0 1px 3px rgba(0,0,0,.08); }
.badge { display: inline-block; padding: 2px 8px; border-radius: 999px; color: #fff;
         font-size: 12px; font-weight: 600; }
input[type=text], textarea { width: 100%; padding: 10px; font-size: 16px; border: 1px solid #d4d4d8;
        border-radius: 8px; margin: 6px 0 10px; }
button, .btn { display: inline-block; background: #1e3a5f; color: #fff; border: 0; cursor: pointer;
        padding: 10px 16px; font-size: 15px; border-radius: 8px; text-decoration: none; }
button.sec { background: #52525b; }
a.item { display: block; color: inherit; text-decoration: none; }
a.item:hover { background: #fafafa; }
.msg { background: #dcfce7; border: 1px solid #86efac; padding: 10px 12px; border-radius: 8px; margin-bottom: 12px; }
.erro { background: #fee2e2; border-color: #fca5a5; }
small { color: #52525b; }
.qr { text-align: center; }
.qr img { width: 220px; height: 220px; }
.tl { list-style: none; padding: 0; }
.tl li { padding: 8px 0 8px 18px; border-left: 3px solid #d4d4d8; position: relative; }
.tl li.feito { border-color: #15803d; }
.laudo { white-space: pre-wrap; background: #fafafa; border: 1px solid #e4e4e7;
         border-radius: 8px; padding: 12px; }
table.fila { width: 100%; border-collapse: collapse; }
table.fila td { padding: 6px 4px; border-bottom: 1px solid #e4e4e7; font-size: 14px; }
"""


def _dt(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return iso


def _badge(status: str) -> str:
    return f'<span class="badge" style="background:{COR[status]}">{ROTULO[status]}</span>'


def layout(titulo: str, corpo: str, nav: bool = True) -> str:
    menu = ('<nav><a href="/tecnico">Técnico</a><a href="/medica">Médica</a></nav>'
            if nav else "")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(titulo)}</title><style>{CSS}</style></head>
<body><header><h1>Plataforma de Laudos — Ambiente de Testes</h1>
<p>Dados 100% fictícios, gerados para demonstração. Sem valor clínico.</p></header>
{menu}<main>{corpo}</main></body></html>"""


def _linha_exame(e, href: str) -> str:
    nasc = f"{e.nascimento[8:10]}/{e.nascimento[5:7]}/{e.nascimento[:4]}"
    return (f'<a class="item card" href="{href}"><strong>{escape(e.paciente)}</strong> '
            f'<small>(nasc. {nasc})</small><br>{e.tipo} de {escape(e.regiao)} — '
            f'{e.data_exame.strftime("%d/%m %H:%M")} — {_badge(e.status)}</a>')


def pagina_tecnico(resultados, fila, nome: str = "", msg: str = "", erro: bool = False) -> str:
    itens = "".join(_linha_exame(e, f"/tecnico/exame/{e.exame_id}") for e in resultados)
    if nome and not resultados:
        itens = '<div class="card">Nenhum exame encontrado com esses dados.</div>'
    aviso = f'<div class="msg{" erro" if erro else ""}">{escape(msg)}</div>' if msg else ""
    corpo = f"""{aviso}
<div class="card"><strong>Fila do dia:</strong> {fila.aguardando} aguardando laudo ·
{fila.encaminhados} encaminhados · {fila.laudados_hoje} laudados hoje ·
mais antigo aguardando há {fila.mais_antigo_dias} dia(s)</div>
<div class="card"><form method="get" action="/tecnico">
<label>Buscar exame por nome do paciente</label>
<input type="text" name="nome" value="{escape(nome)}" placeholder="Ex.: Maria da Silva" autofocus>
<button type="submit">Buscar</button></form></div>
{itens}"""
    return layout("Técnico — buscar exame", corpo)


def pagina_detalhe(e, token: str, msg: str = "", erro: bool = False) -> str:
    nasc = f"{e.nascimento[8:10]}/{e.nascimento[5:7]}/{e.nascimento[:4]}"
    aviso = f'<div class="msg{" erro" if erro else ""}">{escape(msg)}</div>' if msg else ""
    botao = ""
    if e.status == "aguardando_laudo":
        botao = (f'<form method="post" action="/tecnico/exame/{e.exame_id}/encaminhar">'
                 '<button type="submit">Encaminhar para laudo</button></form>')
    corpo = f"""{aviso}
<div class="card"><h2 style="margin-top:0">{escape(e.paciente)}</h2>
<p>Nascimento: {nasc}<br>Exame: {e.tipo} de {escape(e.regiao)}<br>
Realizado em: {_dt(e.data_exame.isoformat())}<br>Status: {_badge(e.status)}
<small>desde {_dt(e.status_desde.isoformat())}</small></p>{botao}</div>
<div class="card qr"><p><strong>QR Code do paciente</strong><br>
<small>O paciente acompanha o exame por este código:</small></p>
<img src="/qr/{escape(token)}.png" alt="QR Code do exame">
<p><small>/exame/{escape(token)}</small></p></div>
<p><a href="/tecnico">← voltar à busca</a></p>"""
    return layout("Detalhe do exame", corpo)


def pagina_medica(fila) -> str:
    itens = "".join(_linha_exame(e, f"/medica/exame/{e.exame_id}") for e in fila)
    if not itens:
        itens = '<div class="card">Fila vazia: nenhum exame aguardando ou encaminhado.</div>'
    corpo = f"<h2 style='margin:4px 0 12px'>Fila da médica</h2>{itens}"
    return layout("Médica — fila", corpo)


def pagina_laudario(e, texto_padrao: str, msg: str = "", erro: bool = False) -> str:
    aviso = f'<div class="msg{" erro" if erro else ""}">{escape(msg)}</div>' if msg else ""
    nasc = f"{e.nascimento[8:10]}/{e.nascimento[5:7]}/{e.nascimento[:4]}"
    if e.status == "laudado":
        form = '<p>Este exame já está laudado.</p>'
    else:
        form = f"""<form method="post" action="/medica/exame/{e.exame_id}/laudar">
<label>Médica responsável</label>
<input type="text" name="medica" placeholder="Ex.: Dra. Nome Fictício" required>
<label>Texto do laudo</label>
<textarea name="texto" rows="7" required>{escape(texto_padrao)}</textarea>
<button type="submit">Liberar laudo</button></form>"""
    corpo = f"""{aviso}
<div class="card"><h2 style="margin-top:0">{escape(e.paciente)}</h2>
<p>Nascimento: {nasc}<br>Exame: {e.tipo} de {escape(e.regiao)}<br>
Realizado em: {_dt(e.data_exame.isoformat())}<br>Status: {_badge(e.status)}</p>{form}</div>
<p><a href="/medica">← voltar à fila</a></p>"""
    return layout("Laudar exame", corpo)


def pagina_paciente(e, laudo) -> str:
    passos = [("Exame realizado", _dt(e.data_exame.isoformat()), True)]
    if e.status in ("encaminhado", "laudado"):
        passos.append(("Encaminhado para laudo",
                       _dt(e.status_desde.isoformat()) if e.status == "encaminhado" else "", True))
    if e.status == "laudado":
        passos.append(("Laudo liberado", _dt(laudo["data_laudo"]) if laudo else "", True))
    else:
        passos.append(("Laudo liberado", "aguardando", False))
    tl = "".join(
        f'<li class="{"feito" if ok else ""}"><strong>{t}</strong>'
        + (f' — <small>{quando}</small>' if quando else "") + "</li>"
        for t, quando, ok in passos)
    bloco_laudo = ""
    if e.status == "laudado" and laudo:
        bloco_laudo = (f'<div class="card"><h3 style="margin-top:0">Laudo</h3>'
                       f'<div class="laudo">{escape(laudo["texto"])}</div>'
                       f'<p><small>Responsável: {escape(laudo["medica"])} · '
                       f'{_dt(laudo["data_laudo"])}</small></p></div>')
    corpo = f"""<div class="card"><h2 style="margin-top:0">{escape(e.paciente)}</h2>
<p>{e.tipo} de {escape(e.regiao)}<br>Status: {_badge(e.status)}</p>
<ul class="tl">{tl}</ul></div>{bloco_laudo}
<p><small>Ambiente de testes com dados fictícios — sem valor clínico.</small></p>"""
    return layout("Acompanhar exame", corpo, nav=False)
