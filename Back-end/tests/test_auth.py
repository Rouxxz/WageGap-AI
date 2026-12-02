# Testes de cadastro, login e 2FA (/api/auth/*). Usam o banco em transação (ver conftest.py).
import jwt

from src import security
from tests.conftest import cabecalho, cnpj_novo, dados_cadastro, email_novo


# ---- cadastro ----

def test_cadastro_com_sucesso(client, banco):
    dados = dados_cadastro()
    resp = client.post("/api/auth/signup", json=dados)

    assert resp.status_code == 200
    assert resp.json() == {"message": "Usuário registrado com sucesso!"}

    # a senha foi gravada como hash bcrypt, nunca em texto puro
    with banco.cursor() as cursor:
        cursor.execute("SELECT senha FROM usuarios WHERE email = %s", (dados["email"],))
        senha_gravada = cursor.fetchone()["senha"]
    assert senha_gravada.startswith("$2") and senha_gravada != dados["senha"]


def test_cadastro_grava_cnpj_formatado(client, banco):
    dados = dados_cadastro(cnpj=cnpj_novo().replace(".", "").replace("/", "").replace("-", ""))
    assert client.post("/api/auth/signup", json=dados).status_code == 200

    with banco.cursor() as cursor:
        cursor.execute("SELECT cnpj FROM empresas WHERE razao_social = %s", (dados["razao_social"],))
        gravado = cursor.fetchone()["cnpj"]
    assert len(gravado) == 18 and gravado[2] == "." and gravado[10] == "/" and gravado[15] == "-"


def test_cadastro_cnpj_invalido_400(client):
    resp = client.post("/api/auth/signup", json=dados_cadastro(cnpj="11.222.333/0001-82"))
    assert resp.status_code == 400
    assert resp.json()["detail"] == "CNPJ inválido."


def test_cadastro_cnpj_duplicado_409(client):
    cnpj_da_empresa = cnpj_novo()
    primeiro = dados_cadastro(cnpj=cnpj_da_empresa)
    segundo = dados_cadastro(cnpj=cnpj_da_empresa)   # outro e-mail, mesma empresa

    assert client.post("/api/auth/signup", json=primeiro).status_code == 200
    resp = client.post("/api/auth/signup", json=segundo)

    assert resp.status_code == 409
    assert "já está cadastrada" in resp.json()["detail"]


def test_cadastro_email_duplicado_400(client):
    dados = dados_cadastro()
    assert client.post("/api/auth/signup", json=dados).status_code == 200

    outro = dados_cadastro(email=dados["email"])   # mesmo e-mail, outro CNPJ
    resp = client.post("/api/auth/signup", json=outro)

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Este e-mail já está registrado."


def test_cadastro_campo_faltando_422(client):
    dados = dados_cadastro()
    del dados["cnpj"]

    resp = client.post("/api/auth/signup", json=dados)

    assert resp.status_code == 422
    assert any(erro["loc"][-1] == "cnpj" for erro in resp.json()["detail"])


def test_cadastro_razao_social_em_branco_400(client):
    resp = client.post("/api/auth/signup", json=dados_cadastro(razao_social="   "))
    assert resp.status_code == 400


# ---- login ----

def test_login_senha_errada_401(client, novo_usuario):
    usuario = novo_usuario()

    resp = client.post("/api/auth/login", json={"email": usuario["email"], "senha": "errada123"})

    assert resp.status_code == 401
    assert resp.json()["detail"] == "E-mail ou senha incorretos."
    assert "token" not in resp.json()


def test_login_email_inexistente_401_mesma_mensagem(client):
    resp = client.post("/api/auth/login", json={"email": email_novo(), "senha": "senha123"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "E-mail ou senha incorretos."


def test_login_com_sucesso_devolve_token(client, novo_usuario):
    usuario = novo_usuario()

    resp = client.post("/api/auth/login", json={"email": usuario["email"], "senha": usuario["senha"]})

    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["user"]["email"] == usuario["email"]
    assert "senha" not in corpo["user"]          # o hash não vai para o navegador

    # o token é assinado, pertence a este usuário e tem validade
    payload = jwt.decode(corpo["token"], security.JWT_SECRET, algorithms=["HS256"])
    assert payload["sub"] == str(usuario["id"])
    assert payload["exp"] - payload["iat"] == security.JWT_EXP_MINUTES * 60


def test_login_faltando_campo_422(client):
    assert client.post("/api/auth/login", json={"email": email_novo()}).status_code == 422


# ---- 2FA ----

def _ligar_2fa(client, usuario):
    resp = client.put("/api/users/me/preferences", json={"dois_fatores": True},
                      headers=cabecalho(usuario["token"]))
    assert resp.status_code == 200


def _login_com_2fa(client, usuario):
    resp = client.post("/api/auth/login", json={"email": usuario["email"], "senha": usuario["senha"]})
    assert resp.status_code == 200
    return resp.json()


def test_login_com_2fa_nao_devolve_token_ainda(client, novo_usuario):
    usuario = novo_usuario()
    _ligar_2fa(client, usuario)

    corpo = _login_com_2fa(client, usuario)

    assert corpo["requires_2fa"] is True
    assert "token" not in corpo and "user" not in corpo
    assert usuario["email"] in security.CODIGOS_2FA


def test_2fa_codigo_correto_devolve_token(client, novo_usuario):
    usuario = novo_usuario()
    _ligar_2fa(client, usuario)
    _login_com_2fa(client, usuario)
    codigo = security.CODIGOS_2FA[usuario["email"]][0]

    resp = client.post("/api/auth/verify-2fa", json={"email": usuario["email"], "codigo": codigo})

    assert resp.status_code == 200
    assert resp.json()["token"]
    assert resp.json()["user"]["email"] == usuario["email"]


def test_2fa_codigo_errado_401(client, novo_usuario):
    usuario = novo_usuario()
    _ligar_2fa(client, usuario)
    _login_com_2fa(client, usuario)
    certo = security.CODIGOS_2FA[usuario["email"]][0]
    errado = "000000" if certo != "000000" else "111111"

    resp = client.post("/api/auth/verify-2fa", json={"email": usuario["email"], "codigo": errado})

    assert resp.status_code == 401
    assert resp.json()["detail"] == "Código inválido."


def test_2fa_codigo_expirado_401(client, novo_usuario):
    usuario = novo_usuario()
    _ligar_2fa(client, usuario)
    _login_com_2fa(client, usuario)
    codigo, _ = security.CODIGOS_2FA[usuario["email"]]
    security.CODIGOS_2FA[usuario["email"]] = (codigo, 0)   # venceu há muito tempo

    resp = client.post("/api/auth/verify-2fa", json={"email": usuario["email"], "codigo": codigo})

    assert resp.status_code == 401
    assert "expirado" in resp.json()["detail"]


def test_2fa_codigo_ja_usado_401(client, novo_usuario):
    usuario = novo_usuario()
    _ligar_2fa(client, usuario)
    _login_com_2fa(client, usuario)
    codigo = security.CODIGOS_2FA[usuario["email"]][0]
    corpo = {"email": usuario["email"], "codigo": codigo}

    assert client.post("/api/auth/verify-2fa", json=corpo).status_code == 200
    assert client.post("/api/auth/verify-2fa", json=corpo).status_code == 401


def test_2fa_sem_login_previo_401(client):
    resp = client.post("/api/auth/verify-2fa", json={"email": email_novo(), "codigo": "123456"})
    assert resp.status_code == 401
