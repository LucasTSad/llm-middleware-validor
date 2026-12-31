"""
Benchmark do detector de PII.

Execução:
    python benchmarks/bench_pii.py

1. O que este script mede?
   Mede duas coisas. A primeira é o custo de execução de
   `PiiDetector.inspect()` em textos de diferentes tamanhos e com
   diferentes quantidades de candidatos. A segunda é o custo de varredura
   de cada padrão de reconhecimento de `_SPECS` isoladamente, no cenário
   sem candidatos, que é a unidade em que o ADR 0015 declara o gatilho.

2. Quais cenários são comparados?
   - Sem candidato: texto sem sequências que correspondam ao formato de CPF.
   - Candidato inválido: texto contendo CPFs que passam pela regex, mas
     são rejeitados pela validação determinística do módulo 11.
   - CPF válido: texto contendo CPFs que passam pela regex e pela
     validação, gerando um `Finding`.

   Os cenários com candidatos utilizam CPFs válidos e inválidos com o
   mesmo formato pontuado, permitindo comparar o custo adicional da
   validação e da criação do `Finding`.

3. Como o custo é medido?
   A normalização ocorre antes da medição e não faz parte do tempo medido.
   Cada entrada já normalizada é processada por `inspect()` N vezes usando
   `perf_counter_ns()`, após 500 iterações de aquecimento. São calculados
   P50, P95 e P99.

4. O que significa custo por caractere?
   É o percentil dividido pelo tamanho do texto de entrada. As duas colunas
   são publicadas e nomeadas pelo estimador, como o `0009:86` exige: o P50
   caracteriza o custo do código e o P95 é o que sustenta afirmação de
   orçamento.

5. Como o custo por padrão é medido?
   Cada `spec.pattern` de `_SPECS` é percorrido com `finditer` sobre o
   texto sem candidatos, com o mesmo N e o mesmo aquecimento da medição
   do detector. O iterador é consumido: `finditer` sozinho não varre o
   texto, apenas constrói o iterador, e medir sem consumir mediria a
   construção.

   A soma dos custos individuais é reportada ao lado do custo do detector
   no mesmo cenário. A diferença entre as duas é o custo de composição —
   o que juntar padrões cobra além da soma deles.

6. O que são os custos marginais?
   O custo marginal de um candidato rejeitado é calculado pela diferença
   entre o P50 do cenário com candidatos inválidos e o P50 do cenário sem
   candidatos, dividida pela quantidade de candidatos.

   O custo marginal de um candidato aceito é calculado da mesma forma,
   usando o cenário com CPFs válidos. A diferença entre os custos dos
   cenários válido e inválido aproxima o custo adicional de
   `to_original_span` e da criação do `Finding`.

7. Quais cenários e parâmetros são utilizados?
   São avaliados textos de 100, 1.000 e 10.000 caracteres. Nos cenários
   adversariais, um CPF é inserido a cada 5 palavras. São utilizados três CPFs
   válidos e três inválidos, alternados ciclicamente dentro de seus respectivos
   cenários.

8. Quais limitações existem?
   Os cenários são artificiais e não representam a distribuição de CPFs
   em prompts reais. A densidade fixa de um CPF a cada 5 palavras produz
   um cenário deliberadamente carregado para medir o custo por candidato.

   O custo por caractere é uma aproximação do custo da varredura e não
   deve ser interpretado como o custo de cada caractere individualmente,
   pois o custo total também depende da quantidade de candidatos
   encontrados e do caminho de validação executado.

   Os resultados são dependentes do ambiente de execução. Por isso,
   P50 é usado para caracterizar o custo do código, enquanto P95 e P99
   ajudam a observar a influência do ambiente.

   O custo por padrão é medido fora do detector, chamando o padrão
   diretamente. Por isso os custos individuais não somam o custo do
   detector por construção: ficam de fora o laço sobre `_SPECS`, o acesso
   ao texto normalizado e a resolução de sobreposição. Essa diferença é o
   que a linha de composição reporta, e não um erro de medição.
"""

import platform
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

from calcular_percentis import calcular_percentis

from prompt_validator.core.contracts import GuardConfig, NormalizedText
from prompt_validator.core.detectors.pii import _CPF_PATTERN, _SPECS, PiiDetector
from prompt_validator.core.normalizer import normalize
from prompt_validator.provenance import get_commit, get_output_path

AQUECIMENTO = 500
N = 10_000

TEXTO = (
    "Preciso que voce reorganize essa tabela de excel com os dados "
    "de clientes, e-mails e telefones de forma que os dados sejam "
    "mostrados na primeira coluna e os telefones na segunda."
)

CPFS_INVALIDOS = (
    "529.982.247-26",
    "374.735.750-41",
    "779.302.530-08",
)

CPFS_VALIDOS = (
    "529.982.247-25",
    "374.735.750-40",
    "779.302.530-07",
)

TAMANHOS = (100, 1_000, 10_000)
TAMANHO_COORDENADA_ADR = 10_000

A_CADA_N_PALAVRA = 5

GATILHO_POR_PADRAO_NS_POR_CHAR = 20  # ADR 0015, P50, padrao individual mais caro
GATILHO_TOTAL_NS_POR_CHAR = 150  # ADR 0015, P95, soma de todos
# dia_03_normalizer_N_10_000.txt, cenario ascii, P50 em 10.000 chars
NORMALIZER_ASCII_P50_NS_POR_CHAR = 305.86

CAMINHO = get_output_path(
    "dia_07_pii_por_padrao", Path(__file__).resolve().parent, "--oficial" in sys.argv, N
)


class ResultadoPadrao(TypedDict):
    chars: int
    p50: int
    p95: int
    p99: int
    p50_custo_por_caractere: float
    p95_custo_por_caractere: float


class Resultado(TypedDict):
    chars: int
    candidatos: int
    findings: int
    p50: int
    p95: int
    p99: int
    p50_custo_por_caractere: float
    p95_custo_por_caractere: float


class Marginais(TypedDict):
    custo_marginal_invalido: float
    custo_marginal_valido: float
    custo_marginal_valido_invalido: float


config = GuardConfig()
detector = PiiDetector()


def criar_texto(base: str, tamanho: int) -> str:
    return (base * ((tamanho // len(base)) + 1))[:tamanho]


def criar_adversarial(texto: str, itens: tuple[str, ...], a_cada_n_palavra: int) -> str:
    palavras = texto.split()
    resultado = []

    for i, palavra in enumerate(palavras, start=1):
        resultado.append(palavra)

        if i % a_cada_n_palavra == 0:
            item = itens[(i // a_cada_n_palavra - 1) % len(itens)]
            resultado.append(item)

    return " ".join(resultado)


def calcular_custo_marginal(
    p50_base: int, p50_cenario: int, quantidade_candidatos: int
) -> float:
    return (p50_cenario - p50_base) / quantidade_candidatos


texto_invalido = criar_adversarial(
    TEXTO,
    CPFS_INVALIDOS,
    A_CADA_N_PALAVRA,
)

texto_valido = criar_adversarial(
    TEXTO,
    CPFS_VALIDOS,
    A_CADA_N_PALAVRA,
)


def medir_padrao(padrao: re.Pattern[str], texto: str) -> tuple[int, int, int]:
    for _ in range(AQUECIMENTO):
        for _ in padrao.finditer(texto):
            pass

    tempos = []

    for _ in range(N):
        inicio = time.perf_counter_ns()

        for _ in padrao.finditer(texto):
            pass

        fim = time.perf_counter_ns()

        tempos.append(fim - inicio)

    return calcular_percentis(tempos)


def medir_inspect(normalized: NormalizedText) -> tuple[int, int, int]:

    for _ in range(AQUECIMENTO):
        detector.inspect(normalized, config)

    tempos = []

    for _ in range(N):
        inicio = time.perf_counter_ns()

        detector.inspect(normalized, config)

        fim = time.perf_counter_ns()

        tempos.append(fim - inicio)

    return calcular_percentis(tempos)


resultados: dict[tuple[int, str], Resultado] = {}
marginais: dict[int, Marginais] = {}
por_padrao: dict[tuple[int, str], ResultadoPadrao] = {}
for tamanho in TAMANHOS:
    textos = {
        "sem_candidato": criar_texto(TEXTO, tamanho),
        "candidato_invalido": criar_texto(texto_invalido, tamanho),
        "cpf_valido": criar_texto(texto_valido, tamanho),
    }

    for nome, texto in textos.items():
        candidatos = _CPF_PATTERN.findall(texto)

        normalized = normalize(texto, config)

        findings = detector.inspect(normalized, config)

        p50, p95, p99 = medir_inspect(normalized)

        resultados[tamanho, nome] = {
            "chars": len(texto),
            "candidatos": len(candidatos),
            "findings": len(findings),
            "p50": p50,
            "p95": p95,
            "p99": p99,
            "p50_custo_por_caractere": p50 / len(texto),
            "p95_custo_por_caractere": p95 / len(texto),
        }
    for spec in _SPECS:
        texto_limpo = textos["sem_candidato"]

        p50, p95, p99 = medir_padrao(spec.pattern, texto_limpo)

        por_padrao[tamanho, spec.rule_id] = {
            "chars": len(texto_limpo),
            "p50": p50,
            "p95": p95,
            "p99": p99,
            "p50_custo_por_caractere": p50 / len(texto_limpo),
            "p95_custo_por_caractere": p95 / len(texto_limpo),
        }

    p50_sem_candidato = resultados[tamanho, "sem_candidato"]["p50"]
    p50_valido = resultados[tamanho, "cpf_valido"]["p50"]
    p50_invalido = resultados[tamanho, "candidato_invalido"]["p50"]

    candidatos_validos = resultados[tamanho, "cpf_valido"]["candidatos"]
    candidatos_invalidos = resultados[tamanho, "candidato_invalido"]["candidatos"]

    marginais[tamanho] = {
        "custo_marginal_invalido": calcular_custo_marginal(
            p50_sem_candidato,
            p50_invalido,
            candidatos_invalidos,
        ),
        "custo_marginal_valido": calcular_custo_marginal(
            p50_sem_candidato,
            p50_valido,
            candidatos_validos,
        ),
        "custo_marginal_valido_invalido": calcular_custo_marginal(
            p50_invalido,
            p50_valido,
            candidatos_validos,
        ),
    }

commit = get_commit(Path(__file__).resolve().parent)

linhas_relatorio = [
    f"Data e Hora: {datetime.now(UTC).isoformat()}",
    f"Commit: {commit}",
    f"Python: {platform.python_version()}",
    f"Plataforma: {platform.platform()}",
    f"Execuções (N): {N}",
    f"Aquecimento: {AQUECIMENTO}",
    f"Tamanhos: {TAMANHOS}",
    f"CPFs inválidos: {CPFS_INVALIDOS}",
    f"CPFs válidos: {CPFS_VALIDOS}",
    f"Injeção: 1 CPF a cada {A_CADA_N_PALAVRA} palavras",
    f"Gatilho ADR 0015, por padrao: "
    f"{GATILHO_POR_PADRAO_NS_POR_CHAR} ns/caractere (P50)",
    f"Gatilho ADR 0015, total: {GATILHO_TOTAL_NS_POR_CHAR} ns/caractere (P95)",
    f"Normalizador, cenario ascii, P50 em 10.000 chars: "
    f"{NORMALIZER_ASCII_P50_NS_POR_CHAR} ns/caractere",
    "",
    "Resultados:",
]

for tamanho in TAMANHOS:
    for nome in ("sem_candidato", "candidato_invalido", "cpf_valido"):
        resultado = resultados[tamanho, nome]

        linhas_relatorio.append(
            f"{tamanho} chars | {nome} | "
            f"P50: {resultado['p50']} ns | "
            f"P95: {resultado['p95']} ns | "
            f"P99: {resultado['p99']} ns | "
            f"Candidatos: {resultado['candidatos']} | "
            f"Findings: {resultado['findings']} | "
            f"P50/caractere: {resultado['p50_custo_por_caractere']:.2f} ns | "
            f"P95/caractere: {resultado['p95_custo_por_caractere']:.2f} ns"
        )

        if nome == "sem_candidato":
            razao_normalizer = (
                resultado["p50_custo_por_caractere"] / NORMALIZER_ASCII_P50_NS_POR_CHAR
            ) * 100

            if tamanho == TAMANHO_COORDENADA_ADR:
                razao_teto = (
                    resultado["p95_custo_por_caractere"] / GATILHO_TOTAL_NS_POR_CHAR
                ) * 100

                teto = f"Razao varredura/teto total (P95): {razao_teto:.2f}%"
            else:
                teto = (
                    "Teto total nao lido neste tamanho: o ADR 0009 afirma "
                    "orcamento ate 10.000 chars"
                )

            linhas_relatorio.append(
                f"{teto} | "
                f"Razao detector/normalizador ascii (P50): {razao_normalizer:.2f}%"
            )

    soma_individuais = sum(
        por_padrao[tamanho, spec.rule_id]["p50_custo_por_caractere"] for spec in _SPECS
    )
    total_medido = resultados[tamanho, "sem_candidato"]["p50_custo_por_caractere"]

    for spec in _SPECS:
        padrao = por_padrao[tamanho, spec.rule_id]
        custo = padrao["p50_custo_por_caractere"]

        if tamanho == TAMANHO_COORDENADA_ADR:
            leitura = (
                "do gatilho por padrao (P50): "
                f"{custo / GATILHO_POR_PADRAO_NS_POR_CHAR * 100:.2f}%"
            )
        else:
            leitura = (
                "fora da coordenada do gatilho, que o ADR 0015 le em "
                f"{TAMANHO_COORDENADA_ADR} chars: custo fixo por chamada nao amortizado"
            )

        linhas_relatorio.append(
            f"{tamanho} chars | {spec.rule_id} | "
            f"P50/caractere: {custo:.2f} ns | "
            f"P95/caractere: {padrao['p95_custo_por_caractere']:.2f} ns | {leitura}"
        )

    composicao = (
        f"composicao: {total_medido - soma_individuais:+.2f} ns/char"
        if tamanho == TAMANHO_COORDENADA_ADR
        else "composicao: nao interpretavel neste tamanho, dois overheads contra um"
    )

    linhas_relatorio.append(
        f"{tamanho} chars | soma dos padroes (P50): {soma_individuais:.2f} ns/char | "
        f"detector medido (P50): {total_medido:.2f} ns/char | {composicao}"
    )

    marginal = marginais[tamanho]

    linhas_relatorio.append(
        f"Marginais: "
        f"custo por candidato rejeitado: "
        f"{marginal['custo_marginal_invalido'] / 1000:.2f} µs | "
        f"custo por candidato aceito (Finding): "
        f"{marginal['custo_marginal_valido'] / 1000:.2f} µs | "
        f"custo de aceitar vs rejeitar: "
        f"{marginal['custo_marginal_valido_invalido'] / 1000:.2f} µs"
    )

relatorio = "\n".join(linhas_relatorio)

print(relatorio)

CAMINHO.parent.mkdir(parents=True, exist_ok=True)
CAMINHO.write_text(relatorio, encoding="utf-8")
