# Casos de conta e recuperação de senha que a documentação de testes (CT08 a CT10, CT14) cita.
from src.routes import auth as rotas_auth
from tests.conftest import cabecalho, email_novo


def test_excluir_conta_com_senha_errada_401(client, novo_usuario):
    usuario = novo_usuario()

    resp = client.request("DELETE", "/api/users/me", json={"senha": "errada123"},
                          headers=cabecalho(usuario["token"]))

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Senha incorreta."
    # 401 de senha errada NÃO leva o cabeçalho que o front usa para detectar sessão vencida
    assert "www-authenticate" not in resp.headers
    # e a conta continua existindo
    assert client.get("/api/users/me/preferences", headers=cabecalho(usuario["token"])).status_code == 200


def test_excluir_conta_com_senha_certa(client, novo_usuario):
    usuario = novo_usuario()
    resp = client.request("DELETE", "/api/users/me", json={"senha": usuario["senha"]},
                          headers=cabecalho(usuario["token"]))
    assert resp.status_code == 200


def test_trocar_senha_curta_400(client, novo_usuario):
    usuario = novo_usuario()
    resp = client.put("/api/users/me/password",
                      json={"senha_atual": usuario["senha"], "nova_senha": "12345"},
                      headers=cabecalho(usuario["token"]))
    assert resp.status_code == 400


def test_trocar_senha_com_senha_atual_errada_401(client, novo_usuario):
    usuario = novo_usuario()
    resp = client.put("/api/users/me/password",
                      json={"senha_atual": "errada123", "nova_senha": "novasenha1"},
                      headers=cabecalho(usuario["token"]))
    assert resp.status_code == 401
    assert "www-authenticate" not in resp.headers


def test_trocar_senha_com_sucesso_vale_no_proximo_login(client, novo_usuario):
    usuario = novo_usuario()
    resp = client.put("/api/users/me/password",
                      json={"senha_atual": usuario["senha"], "nova_senha": "novasenha1"},
                      headers=cabecalho(usuario["token"]))
    assert resp.status_code == 200

    assert client.post("/api/auth/login", json={"email": usuario["email"], "senha": "novasenha1"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": usuario["email"], "senha": usuario["senha"]}).status_code == 401


# ---- recuperação de senha ----

def _pedir_link(client, monkeypatch, email):
    """Pede o link e devolve (resposta, token que iria no e-mail ou None)."""
    capturado = {}
    monkeypatch.setattr(rotas_auth, "enviar_link_recuperacao",
                        lambda destino, token: capturado.update(email=destino, token=token))
    resp = client.post("/api/auth/forgot-password", json={"email": email})
    return resp, capturado.get("token")


def test_recuperacao_email_inexistente_mesma_resposta(client, novo_usuario, monkeypatch):
    existente = novo_usuario()

    resp_existe, token = _pedir_link(client, monkeypatch, existente["email"])
    resp_nao_existe, token_fantasma = _pedir_link(client, monkeypatch, email_novo())

    assert resp_existe.status_code == resp_nao_existe.status_code == 200
    assert resp_existe.json() == resp_nao_existe.json()   # ninguém descobre quais e-mails existem
    assert token and token_fantasma is None               # mas só o e-mail real recebe link


def test_recuperacao_link_so_vale_uma_vez(client, novo_usuario, monkeypatch):
    usuario = novo_usuario()
    _, token = _pedir_link(client, monkeypatch, usuario["email"])

    primeira = client.post("/api/auth/reset-password", json={"token": token, "nova_senha": "novasenha1"})
    segunda = client.post("/api/auth/reset-password", json={"token": token, "nova_senha": "outrasenha2"})

    assert primeira.status_code == 200
    assert segunda.status_code == 400
    assert client.post("/api/auth/login", json={"email": usuario["email"], "senha": "novasenha1"}).status_code == 200


def test_recuperacao_senha_curta_400(client, novo_usuario, monkeypatch):
    usuario = novo_usuario()
    _, token = _pedir_link(client, monkeypatch, usuario["email"])

    resp = client.post("/api/auth/reset-password", json={"token": token, "nova_senha": "12345"})

    assert resp.status_code == 400
    # o link não foi gasto: ainda dá para usá-lo com uma senha válida
    assert client.post("/api/auth/reset-password", json={"token": token, "nova_senha": "novasenha1"}).status_code == 200


def test_recuperacao_token_inventado_400(client):
    resp = client.post("/api/auth/reset-password", json={"token": "token-que-nao-existe", "nova_senha": "novasenha1"})
    assert resp.status_code == 400


def test_novo_pedido_invalida_o_link_anterior(client, novo_usuario, monkeypatch):
    usuario = novo_usuario()
    _, antigo = _pedir_link(client, monkeypatch, usuario["email"])
    _, novo = _pedir_link(client, monkeypatch, usuario["email"])

    assert client.post("/api/auth/reset-password", json={"token": antigo, "nova_senha": "novasenha1"}).status_code == 400
    assert client.post("/api/auth/reset-password", json={"token": novo, "nova_senha": "novasenha1"}).status_code == 200
