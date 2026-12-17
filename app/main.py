"""Plataforma de Laudos — Ambiente de Testes (app web único, implantável).

Junta, num só processo FastAPI:
  (a) a API do Contrato Plataforma v1 (docs/CONTRATO_PLATAFORMA.md do radio-assist),
      consumida pelo núcleo do assistente via HttpRIS — token Bearer obrigatório;
  (b) telas web simples: técnico, médica e a visão do paciente pelo link/QR.

Dados 100% sintéticos (seed.py), gerados no primeiro uso se o banco estiver vazio.
NÃO replica nenhum sistema comercial real. NÃO usar com dados reais.

Variáveis de ambiente:
  API_TOKEN       token Bearer da API do contrato   (padrão: teste-123 — TROQUE)
  URL_BASE        URL pública do app, sem barra final (padrão: https://sandbox.invalid)
  RIS_DB          caminho do arquivo SQLite          (padrão: dados_teste.db)
  SEED_PACIENTES  nº de pacientes fictícios no seed  (padrão: 300)
"""
import hmac
import io
import os
from dataclasses import asdict
from datetime import date

import qrcode
from fastapi import Depends, FastAPI, Form, Header, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from . import views
from .plataforma import URL_BASE, PlataformaRIS, texto_laudo_sintetico
from .seed import popular

API_TOKEN = os.environ.get("API_TOKEN", "teste-123")

ris = PlataformaRIS(os.environ.get("RIS_DB", "dados_teste.db"))
if ris.db.execute("SELECT COUNT(*) FROM pacientes").fetchone()[0] == 0:
    popular(ris, n_pacientes=int(os.environ.get("SEED_PACIENTES", "300")))
    ris.gerar_laudos_iniciais()

app = FastAPI(title="Plataforma de Laudos — Ambiente de Testes")


# ================= API do contrato v1 (só o núcleo consome) =================

def _auth(authorization: str = Header("")):
    if not hmac.compare_digest(authorization, f"Bearer {API_TOKEN}"):
        raise HTTPException(401, "token inválido")


def _json(e):
    d = asdict(e)
    d["data_exame"] = e.data_exame.isoformat()
    d["status_desde"] = e.status_desde.isoformat()
    return d


@app.get("/api/exames", dependencies=[Depends(_auth)])
def api_buscar(nome: str, tipo: str = None, dia: str = None):
    return [_json(e) for e in ris.buscar_exames(
        nome, tipo, date.fromisoformat(dia) if dia else None)]


@app.get("/api/exames/{eid}", dependencies=[Depends(_auth)])
def api_obter(eid: int):
    e = ris.obter_exame(eid)
    if not e:
        raise HTTPException(404)
    return _json(e)


@app.get("/api/exames/{eid}/link", dependencies=[Depends(_auth)])
def api_link(eid: int):
    u = ris.link_exame(eid)
    if not u:
        raise HTTPException(404)
    return {"url": u}


@app.post("/api/exames/{eid}/encaminhar", dependencies=[Depends(_auth)])
def api_encaminhar(eid: int, corpo: dict):
    if not ris.obter_exame(eid):
        raise HTTPException(404)
    r = ris.encaminhar_laudo(eid, corpo.get("solicitante", ""))
    return {"ok": r.ok, "motivo": r.motivo}


@app.get("/api/fila", dependencies=[Depends(_auth)])
def api_fila():
    return asdict(ris.fila_do_dia())


# ================= Telas web (plataforma) =================

@app.get("/", include_in_schema=False)
def raiz():
    return RedirectResponse("/tecnico")


@app.get("/tecnico", response_class=HTMLResponse, include_in_schema=False)
def tela_tecnico(nome: str = "", msg: str = "", erro: int = 0):
    resultados = ris.buscar_exames(nome) if nome else []
    return views.pagina_tecnico(resultados, ris.fila_do_dia(), nome, msg, bool(erro))


@app.get("/tecnico/exame/{eid}", response_class=HTMLResponse, include_in_schema=False)
def tela_detalhe(eid: int, msg: str = "", erro: int = 0):
    e = ris.obter_exame(eid)
    if not e:
        raise HTTPException(404)
    return views.pagina_detalhe(e, ris.token_do_exame(eid), msg, bool(erro))


@app.post("/tecnico/exame/{eid}/encaminhar", include_in_schema=False)
def tela_encaminhar(eid: int):
    r = ris.encaminhar_laudo(eid, "tecnico-web")
    if r.ok:
        return RedirectResponse(f"/tecnico/exame/{eid}?msg=Exame+encaminhado+para+laudo.",
                                status_code=303)
    return RedirectResponse(f"/tecnico/exame/{eid}?erro=1&msg=Nao+encaminhado:+{r.motivo}",
                            status_code=303)


@app.get("/medica", response_class=HTMLResponse, include_in_schema=False)
def tela_medica():
    return views.pagina_medica(ris.fila_medica())


@app.get("/medica/exame/{eid}", response_class=HTMLResponse, include_in_schema=False)
def tela_laudario(eid: int, msg: str = "", erro: int = 0):
    e = ris.obter_exame(eid)
    if not e:
        raise HTTPException(404)
    return views.pagina_laudario(e, texto_laudo_sintetico(e.tipo, e.regiao), msg, bool(erro))


@app.post("/medica/exame/{eid}/laudar", include_in_schema=False)
def tela_laudar(eid: int, texto: str = Form(...), medica: str = Form(...)):
    r = ris.laudar(eid, texto.strip(), medica.strip())
    if r.ok:
        return RedirectResponse("/medica", status_code=303)
    return RedirectResponse(f"/medica/exame/{eid}?erro=1&msg={r.motivo}", status_code=303)


@app.get("/qr/{token}.png", include_in_schema=False)
def qr_png(token: str):
    if not ris.exame_por_token(token):
        raise HTTPException(404)
    buf = io.BytesIO()
    qrcode.make(f"{URL_BASE}/exame/{token}").save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.get("/exame/{token}", response_class=HTMLResponse, include_in_schema=False)
def tela_paciente(token: str):
    e = ris.exame_por_token(token)
    if not e:
        raise HTTPException(404)
    return views.pagina_paciente(e, ris.obter_laudo(e.exame_id))
