# ROTAS DA CONTA (preferências, senha, exportação, exclusão)
# Todas em /users/me: o usuário vem do token (deps.usuario_atual), nunca da URL.
# Assim não existe forma de pedir os dados de outra pessoa trocando um número.
from fastapi import APIRouter, Depends, HTTPException, Response

from src.config import conexao
from src.exportacao import gerar_csv_export
from src.repositories import dashboard, empresas, preferencias, usuarios
from src.routes.deps import usuario_atual
from src.schemas import DeleteAccountSchema, PasswordChangeSchema, PreferencesSchema
from src.security import SENHA_MINIMA, hash_senha, verificar_senha

router = APIRouter(prefix="/users/me", tags=["Conta"])


@router.get("/preferences")
def get_preferences(user: dict = Depends(usuario_atual)):
    with conexao() as cursor:
        return preferencias.buscar(cursor, user["id"])


@router.put("/preferences")
def update_preferences(data: PreferencesSchema, user: dict = Depends(usuario_atual)):
    with conexao() as cursor:
        prefs = preferencias.buscar(cursor, user["id"])
        prefs.update({k: v for k, v in data.dict().items() if v is not None})
        preferencias.salvar(cursor, user["id"], prefs)
    return prefs


@router.put("/password")
def change_password(data: PasswordChangeSchema, user: dict = Depends(usuario_atual)):
    if len(data.nova_senha) < SENHA_MINIMA:
        raise HTTPException(status_code=400, detail=f"A nova senha deve ter ao menos {SENHA_MINIMA} caracteres.")

    # mesmo com token válido, trocar a senha exige a senha atual
    if not verificar_senha(data.senha_atual, user["senha"]):
        raise HTTPException(status_code=401, detail="Senha atual incorreta.")

    with conexao() as cursor:
        usuarios.atualizar_senha(cursor, user["id"], hash_senha(data.nova_senha))

    return {"message": "Senha alterada com sucesso!"}


@router.get("/export")
def export_user_data(user: dict = Depends(usuario_atual)):
    with conexao() as cursor:
        prefs = preferencias.buscar(cursor, user["id"])
        ranking = dashboard.listar_ranking_export(cursor)
        clusters = dashboard.listar_clusters(cursor)

    return Response(
        content=gerar_csv_export(user, prefs, ranking, clusters),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="wagegap-dados.csv"'}
    )


@router.delete("")
def delete_account(data: DeleteAccountSchema, user: dict = Depends(usuario_atual)):
    # mesmo com token válido, excluir a conta exige a senha
    if not verificar_senha(data.senha, user["senha"]):
        raise HTTPException(status_code=401, detail="Senha incorreta.")

    with conexao() as cursor:
        usuarios.excluir(cursor, user["id"])
        if user["id_empresa"]:
            empresas.excluir_se_sem_usuarios(cursor, user["id_empresa"])

    return {"message": "Conta excluída com sucesso."}
