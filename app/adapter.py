"""Contrato entre o núcleo do assistente e QUALQUER sistema de laudos.

Hoje: SqliteRIS (sandbox próprio, dados falsos).
Amanhã: um conector por cliente, implementado SOMENTE com autorização formal
e documentação/contrato do fornecedor. O núcleo nunca muda.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List

AGUARDANDO, ENCAMINHADO, LAUDADO = "aguardando_laudo", "encaminhado", "laudado"


@dataclass
class ExameResumo:
    exame_id: int
    paciente: str
    nascimento: str          # AAAA-MM-DD
    tipo: str                # RX | TC | RM | USG | MAMO
    regiao: str
    data_exame: datetime
    status: str
    status_desde: datetime


@dataclass
class FilaDia:
    aguardando: int
    encaminhados: int
    laudados_hoje: int
    mais_antigo_dias: int


@dataclass
class ResultadoEncaminhar:
    ok: bool
    motivo: str = ""         # preenchido quando ok=False


class RISErro(Exception):
    """Sistema de laudos indisponível ou resposta inválida (o núcleo avisa a equipe e audita)."""


class RISAdapter(ABC):
    @abstractmethod
    def buscar_exames(self, nome: str, tipo: Optional[str] = None,
                      dia: Optional[object] = None) -> List[ExameResumo]:
        """`nome` = texto digitado (pode ter acento/caixa). Regra de precisão do contrato:
        se algum paciente casa a frase inteira (palavras contíguas), devolver SÓ esses;
        senão, os que contêm todas as palavras. Palavras inteiras, nunca trechos."""

    @abstractmethod
    def obter_exame(self, exame_id: int) -> Optional[ExameResumo]: ...

    @abstractmethod
    def link_exame(self, exame_id: int) -> str: ...

    @abstractmethod
    def encaminhar_laudo(self, exame_id: int, solicitante: str) -> ResultadoEncaminhar: ...

    @abstractmethod
    def fila_do_dia(self) -> FilaDia: ...
