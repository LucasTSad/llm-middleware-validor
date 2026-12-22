import pytest

from prompt_validator.core.contracts import (
    Category,
    Finding,
    GuardConfig,
    MaskMode,
    Severity,
)
from prompt_validator.core.detectors.pii import _SPECS, PiiDetector, _overlaps, is_cpf
from prompt_validator.core.masker import mask, rehydrate
from prompt_validator.core.normalizer import normalize


@pytest.mark.parametrize(
    "cpf",
    [
        "52998224725",
        "37473575040",
        "77930253007",
    ],
)
def test_is_cpf_true(cpf):
    assert is_cpf(cpf) is True


@pytest.mark.parametrize(
    "cpf",
    [
        "52998224715",  # DV1 errado
        "52998224726",  # DV2 errado
    ],
)
def test_is_cpf_calculate_dv_errado(cpf):
    assert is_cpf(cpf) is False


@pytest.mark.parametrize(
    "cpf",
    [
        "10000000604",  # DV1: resto == 0
        "10000000280",  # DV2: resto == 0
        "10000000108",  # DV1: resto == 1
        "10000002810",  # DV2: resto == 1
    ],
)
def test_is_cpf_resto_zero_e_um(cpf):
    assert is_cpf(cpf) is True


@pytest.mark.parametrize(
    "cpf",
    [
        "11111111111",
        "00000000000",
    ],
)
def test_is_cpf_digitos_repetidos(cpf):
    assert is_cpf(cpf) is False


@pytest.mark.parametrize(
    "cpf",
    [
        "5299822472",  # 10 dígitos
        "529982247250",  # 12 dígitos
        "",  # vazio
        "529.982.247-25",  # separadores
        "5299822472a",  # letra
        "\uff15" * 11,  # fullwidth: NFKC converte, isascii rejeita
        "\u0665" * 11,  # árabe-índico: isdecimal aceita, isascii rejeita
        "\u00bd" * 11,  # ½: isnumeric aceita, isdecimal rejeita
        "\u00b2" * 11,  # ²: isdigit aceita, isdecimal rejeita
        " 5299822472",  # espaço
    ],
)
def test_is_cpf_invalid_guard(cpf):
    assert is_cpf(cpf) is False


def _inspect(texto: str) -> list[Finding]:
    detector = PiiDetector()
    config = GuardConfig()

    normalized = normalize(texto, config)

    return detector.inspect(normalized, config)


@pytest.mark.parametrize(
    "texto",
    [
        "sem pii",  # sem pii
        "cpf 529.982.247-26",  # dv inválido
        "07290264000176",  # cnpj sem pontuação
        "06.050.842/0001-34",  # cnpj com pontuação
        "1529.982.247-251",  # cpf entre numeros
        "\u0665" * 11,  # árabe índico
    ],
)
def test_inspect_sem_finding(texto):
    assert _inspect(texto) == []


def test_inspect_cpf_com_pontuacao():
    findings = _inspect("cpf 529.982.247-25")

    assert len(findings) == 1

    finding = findings[0]

    assert finding.start == 4
    assert finding.end == 18
    assert finding.matched_type == "cpf"


def test_inspect_cpf_formato_nu():
    findings = _inspect("cpf 52998224725")

    assert len(findings) == 1

    finding = findings[0]

    assert finding.start == 4
    assert finding.end == 15


def test_inspect_cpf_dois_findings():
    findings = _inspect("a 529.982.247-25 b 52998224725")

    assert len(findings) == 2

    assert findings[0].start == 2
    assert findings[0].end == 16
    assert findings[0].matched_type == "cpf"

    assert findings[1].start == 19
    assert findings[1].end == 30
    assert findings[1].matched_type == "cpf"


def test_inspect_cpf_fullwidth_nfkc():
    texto = "\uff15\uff12\uff19.\uff19\uff18\uff12.\uff12\uff14\uff17-\uff12\uff15"
    findings = _inspect(texto)

    assert len(findings) == 1

    finding = findings[0]

    assert finding.start == 0
    assert finding.end == 14
    assert finding.matched_type == "cpf"


def test_inspect_cpf_com_invisivel():
    texto = "cpf 529.982\u200b.247-25"
    findings = _inspect(texto)

    assert len(findings) == 1

    finding = findings[0]

    assert finding.start == 4
    assert finding.end == 19


def test_inspect_finding_nao_expoe_cpf_e_com_score():
    findings = _inspect("cpf 529.982.247-25")

    assert len(findings) == 1
    assert findings[0].score == 1.0
    assert "529.982.247-25" not in repr(findings[0])
    assert "52998224725" not in str(findings[0])


def test_rule_id_nao_se_repete_entre_padroes():
    rule_ids = [spec.rule_id for spec in _SPECS]

    assert len(rule_ids) == len(set(rule_ids)), (
        f"rule_id repetido entre padroes: {rule_ids}"
    )


def test_inspect_email():
    findings = _inspect("contato joao@exemplo.com ok")

    assert len(findings) == 1

    finding = findings[0]

    assert finding.rule_id == "pii.email.v1"
    assert finding.matched_type == "email"
    assert finding.score == 0.6
    assert finding.start == 8
    assert finding.end == 24


@pytest.mark.parametrize(
    "texto",
    [
        "arroba solta @ aqui",  # sem parte local nem dominio
        "sem tld joao@exemplo",  # dominio sem ponto
        "so arroba joao@",  # sem dominio
        "@exemplo.com",  # sem parte local
    ],
)
def test_inspect_email_sem_finding(texto):
    assert _inspect(texto) == []


def test_inspect_cpf_e_email_no_mesmo_texto():
    findings = _inspect("cpf 529.982.247-25 email joao@exemplo.com")

    assert [f.rule_id for f in findings] == ["pii.cpf.v1", "pii.email.v1"]

    assert findings[0].start == 4
    assert findings[0].end == 18

    assert findings[1].start == 25
    assert findings[1].end == 41


def test_cpf_dentro_de_email_suprime_o_email():
    # 0012:163 literal: na sobreposicao, classe validada vence classe plausivel
    findings = _inspect("Contato 52998224725@exemplo.com aqui")

    assert len(findings) == 1

    finding = findings[0]

    assert finding.rule_id == "pii.cpf.v1"
    assert finding.start == 8
    assert finding.end == 19


def test_candidato_de_cpf_reprovado_nao_suprime_email():
    # 0012:135: a supressao vale contra achado, nao contra candidato.
    # 11912345678 casa o padrao de CPF e falha no DV, entao nao e achado
    findings = _inspect("Contato 11912345678@exemplo.com aqui")

    assert len(findings) == 1

    finding = findings[0]

    assert finding.rule_id == "pii.email.v1"
    assert finding.start == 8
    assert finding.end == 31


@pytest.mark.parametrize(
    "texto",
    [
        "Contato 52998224725@exemplo.com aqui",
        "Contato 11912345678@exemplo.com aqui",
        "cpf 529.982.247-25 email joao@exemplo.com",
        "a 529.982.247-25 b 52998224725",
    ],
)
def test_inspect_nao_emite_spans_sobrepostos(texto):
    # precondicao do masker, declarada em 0005:35 e nao validada por ele
    findings = sorted(_inspect(texto), key=lambda f: f.start)

    for anterior, seguinte in zip(findings, findings[1:]):
        assert anterior.end <= seguinte.start, (
            f"spans sobrepostos: ({anterior.start},{anterior.end}) "
            f"e ({seguinte.start},{seguinte.end}) em {texto!r}"
        )


def test_overlaps_adjacente_nao_e_sobreposto():
    # o operador e < e nao <=: spans que se tocam (end == start) nao
    # se sobrepoem. Nenhum padrao de hoje produz spans encostados, entao
    # so a assercao do "encostado" guarda essa escolha
    um = Finding(
        rule_id="test.pii.v1",
        category=Category.PII_DISCLOSURE,
        severity=Severity.MEDIUM,
        start=0,
        end=9,
        matched_type="cartao",
        score=1.0,
    )

    outro = um.model_copy(update={"start": 10, "end": 19})
    encostado = um.model_copy(update={"start": 9, "end": 19})
    dentro = um.model_copy(update={"start": 3, "end": 6})

    assert _overlaps(um, outro) is False
    assert _overlaps(um, encostado) is False
    assert _overlaps(um, dentro) is True


def test_reversibilidade_com_cpf_dentro_de_email():
    # regressao: spans aninhados faziam rehydrate devolver o CPF duplicado
    texto = "Contato 52998224725@exemplo.com aqui"
    config = GuardConfig(mask_mode=MaskMode.REVERSIBLE)

    findings = sorted(
        PiiDetector().inspect(normalize(texto, config), config),
        key=lambda f: f.start,
    )

    mascarado, placeholders = mask(texto, tuple(findings), config)

    assert mascarado == "Contato [CPF_1]@exemplo.com aqui"
    assert rehydrate(mascarado, placeholders) == texto
