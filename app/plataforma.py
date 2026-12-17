"""Camada de PLATAFORMA sobre o mini-RIS de sandbox.

O núcleo do assistente (radio-assist) só enxerga o contrato v1 (adapter.py).
Esta camada é o que a plataforma acrescenta por conta própria e NÃO faz parte
do contrato: laudos, visão do paciente por token/QR e fila da médica.

Tudo aqui é FICTÍCIO: pacientes, exames, médicas e textos de laudo são
gerados sinteticamente. Não replica nenhum sistema comercial real.
"""
import os
import random
from datetime import datetime
from typing import Callable, Optional

from .adapter import LAUDADO, ExameResumo, ResultadoEncaminhar
from .mini_ris import SqliteRIS, _row

# URL pública onde a plataforma está hospedada (sem barra no fim).
# O link/QR do paciente é montado a partir dela: {URL_BASE}/exame/{token}
URL_BASE = os.environ.get("URL_BASE", "https://sandbox.invalid").rstrip("/")

MEDICAS_FICTICIAS = ["Dra. Marina Exemplo", "Dr. Paulo Amostra", "Dra. Carla Demonstração"]


def texto_laudo_sintetico(tipo: str, regiao: str) -> str:
    return (f"Exame de demonstração — {tipo} de {regiao}. "
            "Estruturas visualizadas dentro dos padrões de normalidade neste ambiente de testes. "
            "Nenhuma alteração significativa identificada. "
            "Documento fictício, gerado automaticamente, sem valor clínico.")


class PlataformaRIS(SqliteRIS):
    """SqliteRIS + tabela de laudos e consultas que só a plataforma usa."""

    def __init__(self, path: str, clock: Callable[[], datetime] = datetime.now):
        super().__init__(path, clock)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS laudos(
          exame_id INTEGER PRIMARY KEY REFERENCES exames(id),
          texto TEXT NOT NULL, medica TEXT NOT NULL, data_laudo TEXT NOT NULL);
        """)
        self.db.commit()

    # ---------- link / QR do paciente ----------
    def link_exame(self, exame_id: int) -> str:
        r = self.db.execute("SELECT token FROM exames WHERE id=?", (exame_id,)).fetchone()
        return f"{URL_BASE}/exame/{r['token']}" if r else ""

    def token_do_exame(self, exame_id: int) -> Optional[str]:
        r = self.db.execute("SELECT token FROM exames WHERE id=?", (exame_id,)).fetchone()
        return r["token"] if r else None

    def exame_por_token(self, token: str) -> Optional[ExameResumo]:
        r = self.db.execute(self._SEL + "WHERE e.token=?", (token,)).fetchone()
        return _row(r) if r else None

    # ---------- laudos (só plataforma; NUNCA saem pela API do contrato) ----------
    def obter_laudo(self, exame_id: int):
        r = self.db.execute("SELECT texto, medica, data_laudo FROM laudos WHERE exame_id=?",
                            (exame_id,)).fetchone()
        return dict(r) if r else None

    def gerar_laudos_iniciais(self):
        """Cria laudos sintéticos para os exames já semeados como laudados."""
        rnd = random.Random(7)
        rows = self.db.execute(
            "SELECT id, tipo, regiao, status_desde FROM exames WHERE status=?",
            (LAUDADO,)).fetchall()
        for r in rows:
            self.db.execute(
                "INSERT OR IGNORE INTO laudos(exame_id, texto, medica, data_laudo) VALUES(?,?,?,?)",
                (r["id"], texto_laudo_sintetico(r["tipo"], r["regiao"]),
                 rnd.choice(MEDICAS_FICTICIAS), r["status_desde"]))
        self.db.commit()

    def laudar(self, exame_id: int, texto: str, medica: str) -> ResultadoEncaminhar:
        ex = self.obter_exame(exame_id)
        if not ex:
            return ResultadoEncaminhar(False, "exame inexistente")
        if ex.status == LAUDADO:
            return ResultadoEncaminhar(False, "exame já laudado")
        agora = self.clock().isoformat(timespec="seconds")
        self.db.execute("UPDATE exames SET status=?, status_desde=? WHERE id=?",
                        (LAUDADO, agora, exame_id))
        self.db.execute(
            "INSERT OR REPLACE INTO laudos(exame_id, texto, medica, data_laudo) VALUES(?,?,?,?)",
            (exame_id, texto, medica, agora))
        self.db.commit()
        return ResultadoEncaminhar(True)

    # ---------- fila da médica (aguardando + encaminhados, mais antigos primeiro) ----------
    def fila_medica(self):
        rows = self.db.execute(
            self._SEL + "WHERE e.status IN ('aguardando_laudo','encaminhado') "
                        "ORDER BY e.data_exame ASC").fetchall()
        return [_row(r) for r in rows]
