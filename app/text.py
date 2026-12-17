"""Normalização e interpretação de frases em pt-BR (regras simples, sem IA).

Trocar por um LLM no futuro é possível: basta devolver o mesmo `Parsed`.
"""
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s.lower()).strip()


TIPOS = {
    "RX": ["raio x", "raio-x", "radiografia", "rx"],
    "TC": ["tomografia", "tomo", "tc"],
    "RM": ["ressonancia", "rm"],
    "USG": ["ultrassonografia", "ultrassom", "usg"],
    "MAMO": ["mamografia", "mamo"],
}

# palavras de comando que não fazem parte do nome do paciente
COMANDO = {
    "status", "laudo", "laudado", "laudada", "laudar", "exame", "exames", "link",
    "qr", "qrcode", "code", "manda", "mandar", "mande", "envia", "enviar", "envie",
    "encaminha", "encaminhar", "encaminhe", "ver", "qual", "como", "esta", "ta",
    "paciente", "pacientes", "ja", "saiu", "tem", "pode", "por", "favor", "me",
    "um", "uma", "fila", "do", "dia", "pronto", "pronta", "situacao", "quero", "preciso",
    "consulta", "consultar", "buscar", "busca", "procura", "procurar", "acha", "achar",
}
BORDA = {"de", "da", "do", "dos", "das", "o", "a", "os", "as", "para", "pra", "pro",
         "no", "na", "em", "e", "pelo", "pela", "que"}
LIGACAO = {"de", "da", "do", "dos", "das", "e"}  # ignoradas na busca por nome


@dataclass
class Parsed:
    intent: str                      # status | link | encaminhar | fila | ajuda | desconhecido
    nome: str = ""
    tipo: Optional[str] = None
    data: Optional[date] = None


def _intent(t: str) -> str:
    if re.search(r"\b(ajuda|help|menu|o que voce faz)\b", t):
        return "ajuda"
    if re.search(r"\bfila\b|quantos .*(aguard|pendente)|quantos exames", t):
        return "fila"
    if re.search(r"encaminh|laudar|(mand|envi)\w* .*para (o )?laudo|pro laudo", t):
        return "encaminhar"
    if re.search(r"\blink\b|\bqr\b|qrcode", t):
        return "link"
    if re.search(r"status|laudo|laudad|saiu|pronto|situacao|\bexame\b", t):
        return "status"
    return "desconhecido"


def extract_name(text: str, today: date) -> Parsed:
    """Só extrai nome/tipo/data (usado também quando o usuário responde só o nome)."""
    t = norm(text)
    data = None
    if re.search(r"\bhoje\b", t):
        data = today
        t = re.sub(r"\bhoje\b", " ", t)
    elif re.search(r"\bontem\b", t):
        data = today - timedelta(days=1)
        t = re.sub(r"\bontem\b", " ", t)
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t)
    if m:
        d, mo = int(m.group(1)), int(m.group(2))
        y = int(m.group(3)) if m.group(3) else today.year
        y += 2000 if y < 100 else 0
        try:
            data = date(y, mo, d)
            if not m.group(3) and data > today:
                data = date(y - 1, mo, d)
        except ValueError:
            pass
        t = t.replace(m.group(0), " ")
    tipo = None
    for code, words in TIPOS.items():
        for w in words:
            pat = r"(?<![a-z])" + re.escape(w) + r"(?![a-z])"
            if re.search(pat, t):
                tipo = code
                t = re.sub(pat, " ", t)
                break
        if tipo:
            break
    tokens = [w for w in re.findall(r"[a-z]+", t) if w not in COMANDO]
    while tokens and tokens[0] in BORDA:
        tokens.pop(0)
    while tokens and tokens[-1] in BORDA:
        tokens.pop()
    return Parsed("desconhecido", " ".join(tokens), tipo, data)


def parse(text: str, today: date) -> Parsed:
    p = extract_name(text, today)
    p.intent = _intent(norm(text))
    if p.intent in ("fila", "ajuda"):
        p.nome = ""
    return p


def name_tokens(nome: str):
    return [w for w in norm(nome).split() if w not in LIGACAO]


def casar_nome(consulta: str, nome_norm: str) -> int:
    """0 = não casa | 1 = frase completa (palavras contíguas) | 2 = todas as palavras, em qualquer ordem.

    Palavras inteiras, não trechos: "silva" não casa "silvana".
    """
    q = norm(consulta)
    n = " " + nome_norm + " "
    if q and (" " + q + " ") in n:
        return 1
    palavras = set(nome_norm.split())
    toks = name_tokens(q)
    return 2 if toks and all(t in palavras for t in toks) else 0


def filtrar_por_nome(consulta: str, linhas, get_nome):
    """Se alguém casa a frase inteira, devolve só esses; senão os que casam por palavras."""
    marcadas = [(casar_nome(consulta, get_nome(l)), l) for l in linhas]
    marcadas = [(t, l) for t, l in marcadas if t]
    melhor = min((t for t, _ in marcadas), default=0)
    return [l for t, l in marcadas if t == melhor]
