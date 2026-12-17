"""Gera dados 100% sintéticos, com homônimos propositais. Nada aqui vem de dado real."""
import random
import sys
from datetime import datetime, timedelta

from .adapter import AGUARDANDO, ENCAMINHADO, LAUDADO
from .mini_ris import SqliteRIS
from .text import norm

NOMES = ["Maria", "José", "Ana", "João", "Antônio", "Francisca", "Carlos", "Paulo", "Lucas",
         "Juliana", "Marcos", "Fernanda", "Rafael", "Patrícia", "Luiz", "Aline", "Pedro",
         "Camila", "Bruno", "Sandra", "Ricardo", "Luciana", "Rodrigo", "Cláudia", "Tiago"]
SOBRENOMES = ["Silva", "Santos", "Oliveira", "Souza", "Pereira", "Costa", "Rodrigues", "Almeida",
              "Nascimento", "Lima", "Araújo", "Fernandes", "Carvalho", "Gomes", "Martins",
              "Rocha", "Ribeiro", "Barbosa", "Moreira", "Cardoso", "Teixeira", "Mendes"]
EXAMES = [("RX", "tórax"), ("RX", "joelho"), ("RX", "coluna lombar"), ("RX", "mão"),
          ("TC", "crânio"), ("TC", "abdome"), ("TC", "tórax"), ("RM", "joelho"),
          ("RM", "coluna lombar"), ("USG", "abdome total"), ("USG", "pélvica"), ("MAMO", "bilateral")]
HOMONIMOS = [("Maria da Silva", 3), ("José Santos", 2), ("Ana Paula Souza", 2)]


def _nasc(rnd):
    return (datetime(1940, 1, 1) + timedelta(days=rnd.randint(0, 29000))).date().isoformat()


def _exames(ris, rnd, pid, agora, dias_max=45):
    for _ in range(rnd.randint(1, 3)):
        tipo, reg = rnd.choice(EXAMES)
        idade_h = rnd.randint(1, 30) if rnd.random() < 0.08 else rnd.randint(24, 24 * dias_max)
        quando = agora - timedelta(hours=idade_h)
        if idade_h <= 30:
            status = rnd.choices([AGUARDANDO, ENCAMINHADO, LAUDADO], [6, 2, 2])[0]
        elif idade_h <= 24 * 5:
            status = rnd.choices([AGUARDANDO, ENCAMINHADO, LAUDADO], [2, 1, 7])[0]
        else:
            status = rnd.choices([AGUARDANDO, LAUDADO], [1, 19])[0]
        desde = quando if status == AGUARDANDO else quando + timedelta(hours=rnd.randint(1, 20))
        desde = min(desde, agora)
        ris.db.execute(
            "INSERT INTO exames(paciente_id,tipo,regiao,data_exame,status,status_desde,token) VALUES(?,?,?,?,?,?,?)",
            (pid, tipo, reg, quando.isoformat(timespec="seconds"), status,
             desde.isoformat(timespec="seconds"), "%032x" % rnd.getrandbits(128)))


def popular(ris: SqliteRIS, n_pacientes=800, seed=42, agora=None):
    rnd = random.Random(seed)
    agora = agora or ris.clock()
    nomes = [n for n, k in HOMONIMOS for _ in range(k)]
    nomes += [f"{rnd.choice(NOMES)} {rnd.choice(SOBRENOMES)}" +
              (f" {rnd.choice(SOBRENOMES)}" if rnd.random() < .5 else "")
              for _ in range(n_pacientes - len(nomes))]
    for nome in nomes:
        cur = ris.db.execute("INSERT INTO pacientes(nome,nome_norm,nascimento) VALUES(?,?,?)",
                             (nome, norm(nome), _nasc(rnd)))
        _exames(ris, rnd, cur.lastrowid, agora)
    ris.db.commit()


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "sandbox_ris.db"
    ris = SqliteRIS(path)
    popular(ris)
    print("Sandbox populado em", path)
