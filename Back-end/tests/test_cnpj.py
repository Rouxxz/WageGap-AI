# Testes de src/cnpj.py (não usam banco).
import pytest

from src import cnpj


@pytest.mark.parametrize("valor", [
    "11.222.333/0001-81",     # com pontuação (CT01)
    "11222333000181",         # só números
    " 11.222.333/0001-81 ",   # com espaços nas pontas
    "45.723.174/0001-10",
])
def test_cnpj_numerico_valido(valor):
    assert cnpj.valido(valor) is True


@pytest.mark.parametrize("valor", [
    "12ABC34501DE35",         # exemplo oficial da Receita (alfanumérico)
    "12.ABC.345/01DE-35",
    "12.abc.345/01de-35",     # minúsculas são aceitas
])
def test_cnpj_alfanumerico_valido(valor):
    assert cnpj.valido(valor) is True


@pytest.mark.parametrize("valor", [
    "11.222.333/0001-82",     # último dígito trocado (CT02)
    "11.222.333/0001-91",     # primeiro dígito verificador trocado
    "11.222.334/0001-81",     # um dígito da base trocado
    "12ABC34501DE36",         # alfanumérico com dígito errado
])
def test_cnpj_com_digito_verificador_errado(valor):
    assert cnpj.valido(valor) is False


@pytest.mark.parametrize("valor", [
    "00000000000000", "11111111111111", "99999999999999", "AAAAAAAAAAAAAA",
])
def test_cnpj_sequencia_repetida(valor):
    assert cnpj.valido(valor) is False


@pytest.mark.parametrize("valor", [
    None, "", "   ", "123", "1122233300018", "112223330001811",  # tamanhos errados
    "11.222.333/0001-8A",     # os 2 últimos caracteres precisam ser números
    "11.222.333/0001-8!",
])
def test_cnpj_formato_invalido(valor):
    assert cnpj.valido(valor) is False


def test_normalizar_tira_pontuacao_e_poe_maiusculo():
    assert cnpj.normalizar("12.abc.345/01de-35") == "12ABC34501DE35"
    assert cnpj.normalizar(None) == ""


def test_formatar():
    assert cnpj.formatar("11222333000181") == "11.222.333/0001-81"
    assert cnpj.formatar("11.222.333/0001-81") == "11.222.333/0001-81"
    assert cnpj.formatar("12abc34501de35") == "12.ABC.345/01DE-35"
    assert len(cnpj.formatar("11222333000181")) == 18   # cabe no VARCHAR(18) do banco
