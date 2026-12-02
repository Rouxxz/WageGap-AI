# Dependências do FastAPI usadas pelas rotas.
#
# usuario_atual lê o cabeçalho "Authorization: Bearer <token>", confere a
# assinatura e a validade do token (security.ler_token_sessao) e devolve o
# usuário dono dele. Sem token, ou com token inválido/vencido, a rota nem roda:
# a resposta é 401.
#
#   @router.get("/rota")
#   def rota(user: dict = Depends(usuario_atual)): ...
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.config import conexao
from src.repositories import usuarios
from src.security import ler_token_sessao

# auto_error=False: a mensagem de erro fica por nossa conta (em português).
# O HTTPBearer também faz aparecer o botão "Authorize" no /docs.
_bearer = HTTPBearer(auto_error=False)


def _nao_autorizado(mensagem):
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=mensagem,
        headers={"WWW-Authenticate": "Bearer"},
    )


def usuario_atual(credenciais: HTTPAuthorizationCredentials = Depends(_bearer)):
    if credenciais is None:
        raise _nao_autorizado("Faça login para continuar.")

    user_id = ler_token_sessao(credenciais.credentials)
    if user_id is None:
        raise _nao_autorizado("Sessão inválida ou expirada. Faça login novamente.")

    # a conta pode ter sido excluída depois que o token foi emitido
    with conexao() as cursor:
        user = usuarios.buscar_por_id(cursor, user_id)
    if not user:
        raise _nao_autorizado("Sessão inválida ou expirada. Faça login novamente.")

    return user
