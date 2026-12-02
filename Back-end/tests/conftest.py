# Preparação dos testes automatizados (pytest).
#
# ISOLAMENTO DO BANCO: os testes usam o MySQL de desenvolvimento, mas dentro de
# UMA transação que nunca é confirmada. Cada teste:
#   1. abre uma conexão real e inicia a transação;
#   2. entrega essa conexão às rotas no lugar de config.get_db_connection;
#   3. no fim, faz ROLLBACK: nada do que o teste gravou (usuários, empresas,
#      tokens...) chega a existir para o resto do sistema.
# Cada `with conexao()` das rotas ganha um SAVEPOINT: o commit vira "RELEASE" e
# o rollback (erro dentro da rota, como um 409) desfaz só aquela operação, sem
# apagar o que o teste já tinha criado antes.
#
# Limite: o contador AUTO_INCREMENT do MySQL não volta no rollback, então os ids
# dos próximos cadastros reais pulam alguns números. Os dados em si não ficam.
import itertools
import uuid

import jwt
import pytest
from fastapi.testclient import TestClient

from src import config, cnpj, security
from src.main import app


class _ConexaoDeTeste:
    """Faz o papel da conexão que o conexao() espera, sem confirmar nada de verdade."""

    _contador = itertools.count(1)

    def __init__(self, real):
        self._real = real
        self._savepoint = f"teste_{next(self._contador)}"
        self._executar(f"SAVEPOINT {self._savepoint}")

    def _executar(self, sql):
        with self._real.cursor() as cursor:
            cursor.execute(sql)

    def cursor(self, *args, **kwargs):
        return self._real.cursor(*args, **kwargs)

    def commit(self):
        self._executar(f"RELEASE SAVEPOINT {self._savepoint}")

    def rollback(self):
        self._executar(f"ROLLBACK TO SAVEPOINT {self._savepoint}")

    def close(self):
        pass  # quem fecha a conexão real é a fixture `banco`


@pytest.fixture
def banco(monkeypatch):
    real = config.get_db_connection()
    monkeypatch.setattr(config, "get_db_connection", lambda: _ConexaoDeTeste(real))
    yield real
    real.rollback()   # descarta tudo o que o teste gravou
    real.close()


@pytest.fixture(autouse=True)
def _sem_efeitos_externos(monkeypatch):
    # nenhum teste envia e-mail de verdade, mesmo que exista Back-end/.env com SMTP
    monkeypatch.setattr(security, "_enviar_email", lambda *a, **k: None)
    security.CODIGOS_2FA.clear()
    yield
    security.CODIGOS_2FA.clear()


@pytest.fixture
def client(banco):
    # raise_server_exceptions=False: um erro inesperado vira resposta 500,
    # como acontece de verdade, em vez de estourar dentro do teste
    return TestClient(app, raise_server_exceptions=False)


# ---- dados de apoio ----

def cnpj_novo():
    """CNPJ válido e diferente a cada chamada (formatado: 12.345.678/0001-95)."""
    while True:
        base = uuid.uuid4().int
        base = str(base)[-12:].zfill(12)
        if len(set(base)) == 1:
            continue
        dv1 = cnpj._digito(base)
        dv2 = cnpj._digito(base + dv1)
        return cnpj.formatar(base + dv1 + dv2)


def email_novo():
    return f"teste-{uuid.uuid4().hex[:12]}@exemplo.com"


def dados_cadastro(**sobrescrever):
    dados = {
        "nome": "Pessoa de Teste",
        "email": email_novo(),
        "senha": "senha123",
        "razao_social": "Empresa de Teste LTDA",
        "cnpj": cnpj_novo(),
    }
    dados.update(sobrescrever)
    return dados


@pytest.fixture
def novo_usuario(client):
    """Cadastra e faz login pela API. Devolve email, senha, id e token."""

    def criar(**sobrescrever):
        dados = dados_cadastro(**sobrescrever)
        assert client.post("/api/auth/signup", json=dados).status_code == 200
        resp = client.post("/api/auth/login",
                           json={"email": dados["email"], "senha": dados["senha"]})
        assert resp.status_code == 200
        corpo = resp.json()
        return {
            "email": dados["email"],
            "senha": dados["senha"],
            "cnpj": dados["cnpj"],
            "id": corpo["user"]["id"],
            "token": corpo["token"],
        }

    return criar


def cabecalho(token):
    return {"Authorization": f"Bearer {token}"}


def token_com(sub, segredo=None, expira_em=3600, algoritmo="HS256"):
    """Cria um token como o da API, mas com o conteúdo que o teste quiser."""
    import time
    agora = int(time.time())
    payload = {"sub": str(sub), "iat": agora, "exp": agora + expira_em}
    return jwt.encode(payload, segredo or security.JWT_SECRET, algorithm=algoritmo)
