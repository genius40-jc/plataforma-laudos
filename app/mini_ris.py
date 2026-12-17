"""Mini-RIS de sandbox. Tudo aqui é FICTÍCIO. Não replica nenhum sistema real."""
import sqlite3
from datetime import datetime
from typing import Callable, List, Optional

from .adapter import (AGUARDANDO, ENCAMINHADO, LAUDADO, ExameResumo, FilaDia,
                      RISAdapter, ResultadoEncaminhar)
from .text import filtrar_por_nome, name_tokens, norm

SCHEMA = """
CREATE TABLE IF NOT EXISTS pacientes(
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL, nome_norm TEXT NOT NULL, nascimento TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS exames(
  id INTEGER PRIMARY KEY, paciente_id INTEGER NOT NULL REFERENCES pacientes(id),
  tipo TEXT NOT NULL, regiao TEXT NOT NULL, data_exame TEXT NOT NULL,
  status TEXT NOT NULL, status_desde TEXT NOT NULL, token TEXT UNIQUE NOT NULL);
CREATE INDEX IF NOT EXISTS ix_pac_nome ON pacientes(nome_norm);
CREATE INDEX IF NOT EXISTS ix_ex_data ON exames(data_exame);
"""
BASE_URL = "https://sandbox.invalid/exame/"   # domínio .invalid: nunca resolve


def _row(r) -> ExameResumo:
    return ExameResumo(r["id"], r["nome"], r["nascimento"], r["tipo"], r["regiao"],
                       datetime.fromisoformat(r["data_exame"]), r["status"],
                       datetime.fromisoformat(r["status_desde"]))


class SqliteRIS(RISAdapter):
    def __init__(self, path: str = ":memory:", clock: Callable[[], datetime] = datetime.now):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.clock = clock

    _SEL = ("SELECT e.id, p.nome, p.nome_norm, p.nascimento, e.tipo, e.regiao, e.data_exame, "
            "e.status, e.status_desde FROM exames e JOIN pacientes p ON p.id=e.paciente_id ")

    def buscar_exames(self, nome, tipo=None, dia=None) -> List[ExameResumo]:
        tokens = name_tokens(nome)
        if not tokens:
            return []
        sql, args = self._SEL + "WHERE 1=1", []
        for tk in tokens:
            sql += " AND p.nome_norm LIKE ?"
            args.append(f"%{norm(tk)}%")
        if tipo:
            sql += " AND e.tipo=?"; args.append(tipo)
        if dia:
            sql += " AND date(e.data_exame)=?"; args.append(dia.isoformat())
        sql += " ORDER BY e.data_exame DESC LIMIT 200"
        linhas = filtrar_por_nome(nome, self.db.execute(sql, args).fetchall(), lambda r: r["nome_norm"])
        return [_row(r) for r in linhas[:50]]

    def obter_exame(self, exame_id):
        r = self.db.execute(self._SEL + "WHERE e.id=?", (exame_id,)).fetchone()
        return _row(r) if r else None

    def link_exame(self, exame_id):
        r = self.db.execute("SELECT token FROM exames WHERE id=?", (exame_id,)).fetchone()
        return BASE_URL + r["token"] if r else ""

    def encaminhar_laudo(self, exame_id, solicitante) -> ResultadoEncaminhar:
        ex = self.obter_exame(exame_id)
        if not ex:
            return ResultadoEncaminhar(False, "exame inexistente")
        if ex.status != AGUARDANDO:
            return ResultadoEncaminhar(False, f"status atual: {ex.status}")
        self.db.execute("UPDATE exames SET status=?, status_desde=? WHERE id=?",
                        (ENCAMINHADO, self.clock().isoformat(timespec="seconds"), exame_id))
        self.db.commit()
        return ResultadoEncaminhar(True)

    def fila_do_dia(self) -> FilaDia:
        hoje = self.clock().date().isoformat()
        q = lambda s, a=(): self.db.execute(s, a).fetchone()[0]
        aguard = q("SELECT COUNT(*) FROM exames WHERE status=?", (AGUARDANDO,))
        enc = q("SELECT COUNT(*) FROM exames WHERE status=?", (ENCAMINHADO,))
        laud = q("SELECT COUNT(*) FROM exames WHERE status=? AND date(status_desde)=?", (LAUDADO, hoje))
        old = self.db.execute("SELECT MIN(data_exame) m FROM exames WHERE status=?", (AGUARDANDO,)).fetchone()["m"]
        dias = (self.clock() - datetime.fromisoformat(old)).days if old else 0
        return FilaDia(aguard, enc, laud, dias)
