# Erro inesperado vira 500 com mensagem genérica; o detalhe só vai para o log.
import logging

import pymysql

from src import config
from src.main import MSG_ERRO_INTERNO

SEGREDO = "Access denied for user 'dev_user'@'172.18.0.3' (host interno-db-prod)"


def _banco_quebrado(monkeypatch):
    def conectar():
        raise pymysql.err.OperationalError(1045, SEGREDO)
    monkeypatch.setattr(config, "get_db_connection", conectar)


def test_erro_do_banco_vira_500_generico(client, monkeypatch):
    _banco_quebrado(monkeypatch)

    resp = client.post("/api/auth/login", json={"email": "a@b.com", "senha": "senha123"})

    assert resp.status_code == 500
    assert resp.json() == {"detail": MSG_ERRO_INTERNO}
    # nada de usuário do banco, IP, host ou nome de exceção na resposta
    for pista in ("dev_user", "172.18", "interno-db-prod", "Access denied", "OperationalError", "Traceback"):
        assert pista not in resp.text


def test_detalhe_do_erro_vai_para_o_log(client, monkeypatch, caplog):
    _banco_quebrado(monkeypatch)

    with caplog.at_level(logging.ERROR, logger="uvicorn.error"):
        client.post("/api/auth/login", json={"email": "a@b.com", "senha": "senha123"})

    assert SEGREDO in caplog.text   # quem opera o sistema vê o motivo no log


def test_erro_500_tambem_leva_cabecalhos_de_cors(client, monkeypatch):
    _banco_quebrado(monkeypatch)

    resp = client.post("/api/auth/login", json={"email": "a@b.com", "senha": "senha123"},
                       headers={"Origin": "http://localhost:8080"})

    assert resp.status_code == 500
    assert resp.headers["access-control-allow-origin"] == "http://localhost:8080"


def test_cors_nao_libera_origem_desconhecida(client):
    resp = client.get("/api/kpis", headers={"Origin": "http://site-malicioso.example"})
    assert "access-control-allow-origin" not in resp.headers
