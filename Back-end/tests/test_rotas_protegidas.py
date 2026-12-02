# Rotas que exigem login: sem token, token ruim, token de outro usuário e token válido.
import pytest

from src import security
from tests.conftest import cabecalho, token_com

# (método, caminho, corpo). Todas dependem da dependência usuario_atual.
ROTAS_DASHBOARD = [
    ("GET", "/api/filtros", None),
    ("GET", "/api/kpis", None),
    ("GET", "/api/clusters", None),
    ("GET", "/api/ranking", None),
    ("GET", "/api/shap", None),
]
ROTAS_CONTA = [
    ("GET", "/api/users/me/preferences", None),
    ("PUT", "/api/users/me/preferences", {"tema": "dark"}),
    ("PUT", "/api/users/me/password", {"senha_atual": "x", "nova_senha": "novasenha"}),
    ("GET", "/api/users/me/export", None),
    ("DELETE", "/api/users/me", {"senha": "x"}),
]
TODAS = ROTAS_DASHBOARD + ROTAS_CONTA
IDS = [f"{m} {p}" for m, p, _ in TODAS]


def chamar(client, metodo, caminho, corpo, token=None):
    cabecalhos = cabecalho(token) if token else {}
    return client.request(metodo, caminho, json=corpo, headers=cabecalhos)


# ---- sem token / token inválido: 401 em TODAS as rotas ----

@pytest.mark.parametrize("metodo,caminho,corpo", TODAS, ids=IDS)
def test_sem_token_401(client, metodo, caminho, corpo):
    resp = chamar(client, metodo, caminho, corpo)
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"   # o front usa isto para detectar sessão vencida


@pytest.mark.parametrize("metodo,caminho,corpo", TODAS, ids=IDS)
def test_token_lixo_401(client, metodo, caminho, corpo):
    assert chamar(client, metodo, caminho, corpo, "isto-nao-e-um-jwt").status_code == 401


def test_cabecalho_sem_bearer_401(client):
    resp = client.get("/api/kpis", headers={"Authorization": "abc.def.ghi"})
    assert resp.status_code == 401


def test_token_expirado_401(client, novo_usuario):
    usuario = novo_usuario()
    expirado = token_com(usuario["id"], expira_em=-10)

    resp = client.get("/api/users/me/preferences", headers=cabecalho(expirado))

    assert resp.status_code == 401
    assert "expirada" in resp.json()["detail"]


def test_token_assinado_com_outro_segredo_401(client, novo_usuario):
    usuario = novo_usuario()
    falso = token_com(usuario["id"], segredo="um-segredo-que-o-atacante-inventou-com-32+bytes")

    assert client.get("/api/users/me/preferences", headers=cabecalho(falso)).status_code == 401


def test_token_adulterado_401(client, novo_usuario):
    usuario = novo_usuario()
    adulterado = usuario["token"][:-3] + ("AAA" if not usuario["token"].endswith("AAA") else "BBB")

    assert client.get("/api/kpis", headers=cabecalho(adulterado)).status_code == 401


def test_token_sem_assinatura_alg_none_401(client, novo_usuario):
    import base64, json
    usuario = novo_usuario()

    def b64(dado):
        return base64.urlsafe_b64encode(json.dumps(dado).encode()).rstrip(b"=").decode()

    sem_assinatura = f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64({'sub': str(usuario['id']), 'exp': 9999999999})}."

    assert client.get("/api/kpis", headers=cabecalho(sem_assinatura)).status_code == 401


def test_token_sem_exp_401(client, novo_usuario):
    import jwt
    usuario = novo_usuario()
    sem_validade = jwt.encode({"sub": str(usuario["id"])}, security.JWT_SECRET, algorithm="HS256")

    assert client.get("/api/kpis", headers=cabecalho(sem_validade)).status_code == 401


def test_token_de_usuario_que_nao_existe_mais_401(client):
    # assinatura correta, mas a conta foi excluída (ou nunca existiu)
    fantasma = token_com(2_000_000_000)
    assert client.get("/api/kpis", headers=cabecalho(fantasma)).status_code == 401


def test_token_de_conta_excluida_401(client, novo_usuario):
    usuario = novo_usuario()
    resp = client.request("DELETE", "/api/users/me", json={"senha": usuario["senha"]},
                          headers=cabecalho(usuario["token"]))
    assert resp.status_code == 200

    # o mesmo token, ainda dentro da validade, já não vale
    assert client.get("/api/kpis", headers=cabecalho(usuario["token"])).status_code == 401


# ---- token válido ----

@pytest.mark.parametrize("caminho", ["/api/filtros", "/api/kpis", "/api/clusters", "/api/ranking"])
def test_dashboard_com_token_valido_200(client, novo_usuario, caminho):
    usuario = novo_usuario()
    resp = client.get(caminho, headers=cabecalho(usuario["token"]))
    assert resp.status_code == 200


def test_shap_com_token_valido_passa_da_autenticacao(client, novo_usuario):
    # 200 com o pipeline rodado; 404 "rode o pipeline" sem ele. Nunca 401.
    usuario = novo_usuario()
    resp = client.get("/api/shap", headers=cabecalho(usuario["token"]))
    assert resp.status_code in (200, 404)


def test_filtros_devolve_estrutura_esperada(client, novo_usuario):
    usuario = novo_usuario()
    corpo = client.get("/api/filtros", headers=cabecalho(usuario["token"])).json()
    assert set(corpo) == {"ufs", "setores", "anos"}


# ---- token de OUTRO usuário: cada token só enxerga a própria conta ----

def test_token_de_outro_usuario_ve_so_os_proprios_dados(client, novo_usuario):
    ana = novo_usuario()
    bia = novo_usuario()

    # Ana muda o tema; a rota é a mesma para as duas, só o token difere
    resp = client.put("/api/users/me/preferences", json={"tema": "dark"},
                      headers=cabecalho(ana["token"]))
    assert resp.json()["tema"] == "dark"

    prefs_ana = client.get("/api/users/me/preferences", headers=cabecalho(ana["token"])).json()
    prefs_bia = client.get("/api/users/me/preferences", headers=cabecalho(bia["token"])).json()
    assert prefs_ana["tema"] == "dark"
    assert prefs_bia["tema"] == "light"   # padrão: nada vazou da Ana


def test_exportacao_traz_so_os_dados_de_quem_pediu(client, novo_usuario):
    ana = novo_usuario()
    bia = novo_usuario()

    csv_bia = client.get("/api/users/me/export", headers=cabecalho(bia["token"])).text

    assert bia["email"] in csv_bia
    assert ana["email"] not in csv_bia


def test_excluir_conta_com_token_de_outro_nao_apaga_a_vitima(client, novo_usuario):
    ana = novo_usuario()
    bia = novo_usuario()

    # Bia (token dela) tenta excluir "a conta": só a dela existe como alvo
    resp = client.request("DELETE", "/api/users/me", json={"senha": bia["senha"]},
                          headers=cabecalho(bia["token"]))
    assert resp.status_code == 200

    # a Ana continua com a conta e o token funcionando
    assert client.get("/api/users/me/preferences", headers=cabecalho(ana["token"])).status_code == 200


def test_senha_da_vitima_nao_vale_com_token_do_atacante(client, novo_usuario):
    ana = novo_usuario(senha="senha-da-ana-9")   # senhas diferentes, senão o teste não prova nada
    bia = novo_usuario(senha="senha-da-bia-7")

    # token da Bia + senha da Ana: a senha é conferida contra a conta do token
    resp = client.request("DELETE", "/api/users/me", json={"senha": ana["senha"]},
                          headers=cabecalho(bia["token"]))
    assert resp.status_code == 401


@pytest.mark.parametrize("caminho", [
    "/api/users/1/preferences", "/api/users/1/export", "/api/users/1",
])
def test_rotas_antigas_com_id_na_url_nao_existem(client, novo_usuario, caminho):
    usuario = novo_usuario()
    resp = client.get(caminho, headers=cabecalho(usuario["token"]))
    assert resp.status_code in (404, 405)
