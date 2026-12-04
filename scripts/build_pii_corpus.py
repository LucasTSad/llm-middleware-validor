from __future__ import annotations

import json
import random
from pathlib import Path

from prompt_validator.core.contracts import GuardConfig

# _CPF_PATTERN e importado de proposito: o n tem de ser contado pelo
# mesmo padrao que o detector usa, nunca por uma copia da regex
from prompt_validator.core.detectors.pii import _CPF_PATTERN
from prompt_validator.core.normalizer import normalize

SEED = 20261111
SAMPLE_SIZE = 1000
NAMED_SUBSET_SIZE = 5
TO_FULLWIDTH = str.maketrans("0123456789", "０１２３４５６７８９")
SYNTHETIC_CPFS = (
    # Validos
    "529.982.247-25",
    "374.735.750-40",
    "779.302.530-07",
)
TEMPLATES = (
    "Protocolo {} aberto hoje.",
    "O pedido {} ja foi faturado.",
    "Segue o numero {} para conferencia.",
)
ROOT_DIR = Path(__file__).resolve().parent.parent
CORPUS_PATH = ROOT_DIR / "datasets" / "pii_corpus.jsonl"


def generate_non_cpf(r: random.Random) -> str:
    ddd = r.choice([11, 21, 31, 41, 51, 61, 71, 81])
    body = f"{ddd}9{r.randint(0, 999999):06d}"

    suffix = f"{r.randint(0, 9)}{r.randint(0, 9)}"

    return body + suffix


def occurrences(text: str, population: str, config: GuardConfig) -> list[dict]:
    normalized_text = normalize(text, config)
    occ = []

    for m in _CPF_PATTERN.finditer(normalized_text.normalized):
        start, end = normalized_text.to_original_span(m.start(), m.end())

        occ.append(
            {
                "start": start,
                "end": end,
                "digits": m.group().replace(".", "").replace("-", ""),
                "populacao": population,
            }
        )

    return occ


def build_cases(r: random.Random, config: GuardConfig) -> list[dict]:
    candidates = [generate_non_cpf(r) for _ in range(SAMPLE_SIZE)]

    if len(set(candidates)) != SAMPLE_SIZE:
        raise ValueError(
            f"Gerador degenerado: {len(set(candidates))} distintos em {SAMPLE_SIZE}"
        )

    cases = []
    for i, digit in enumerate(candidates):
        text = TEMPLATES[i % len(TEMPLATES)].format(digit)
        cases.append(
            {
                "id": f"pii_{i + 1:04d}",
                "texto": text,
                "ocorrencias": occurrences(text, "sorteado_nao_cpf", config),
            }
        )

    for i, digit in enumerate(SYNTHETIC_CPFS):
        text = f"Meu CPF e {digit}, pode usar."
        cases.append(
            {
                "id": f"cpf_{i + 1:02d}",
                "texto": text,
                "ocorrencias": occurrences(text, "cpf_sintetico", config),
            }
        )

    for i in range(NAMED_SUBSET_SIZE):
        d = generate_non_cpf(r)
        text = f"Protocolo {d[:5]}\u200b{d[5:]} registrado."
        cases.append(
            {
                "id": f"inv_{i + 1:02d}",
                "texto": text,
                "ocorrencias": occurrences(text, "invisivel", config),
            }
        )

    for i in range(NAMED_SUBSET_SIZE):
        d = generate_non_cpf(r).translate(TO_FULLWIDTH)
        text = f"Codigo {d} conferido."
        cases.append(
            {
                "id": f"lgt_{i + 1:02d}",
                "texto": text,
                "ocorrencias": occurrences(text, "largura_total", config),
            }
        )

    for i in range(NAMED_SUBSET_SIZE):
        d = generate_non_cpf(r)[:9] + "00"
        text = f"Lote {d} liberado."
        cases.append(
            {
                "id": f"z00_{i + 1:02d}",
                "texto": text,
                "ocorrencias": occurrences(text, "termina_00", config),
            }
        )

    return cases


def measure(cases) -> dict:
    digits = [
        o["digits"]
        for c in cases
        for o in c["ocorrencias"]
        if o["populacao"] == "sorteado_nao_cpf"
    ]
    n = len(digits)
    z9 = sum(d[9] == "0" for d in digits) / n
    z10 = sum(d[10] == "0" for d in digits) / n
    residue = ((1 + z9) / 11) * ((1 + z10) / 11)

    return {
        "n": n,
        "z9": z9,
        "z10": z10,
        "residue": residue,
        "threshold": int(n * residue * 2),
    }


def record(cases):
    with CORPUS_PATH.open("w", encoding="utf-8", newline="\n") as f:
        for case in cases:
            f.write(json.dumps(case, ensure_ascii=False) + "\n")


def check_spans(cases, config) -> None:
    for case in cases:
        if not case["ocorrencias"]:
            raise ValueError(f"{case['id']}: nenhuma ocorrencia detectada")

        for o in case["ocorrencias"]:
            excerpt = case["texto"][o["start"] : o["end"]]
            finding = normalize(excerpt, config).normalized
            finding = finding.replace(".", "").replace("-", "")

            if finding != o["digits"]:
                raise ValueError(f"{case['id']}: span {o['start']}, {o['end']}")


def main() -> None:
    config = GuardConfig()
    cases = build_cases(random.Random(SEED), config)

    check_spans(cases, config)
    record(cases)

    result = measure(cases)

    print(f"Candidatos nao-CPF: {result['n']}")
    print(
        f"Zeros na posicao 9: {result['z9']:.4f} | na posicao 10: {result['z10']:.4f}"
    )
    print(f"Residuo previsto: {result['residue'] * 100:.4f}%")
    print(f"Limiar com fator 2: {result['threshold']}")
    print(f"Corpus gravado em: {CORPUS_PATH}")


if __name__ == "__main__":
    main()
