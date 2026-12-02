import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from src.routes import router as api_router

app = FastAPI(
    title="API Wage Gap",
    description="API para análise de disparidade salarial e indicadores",
    version="1.0.0"
)

# Logger do próprio uvicorn: já sai formatado em "docker compose logs backend"
logger = logging.getLogger("uvicorn.error")

MSG_ERRO_INTERNO = "Erro interno no servidor. Tente novamente em instantes."

# Erro inesperado em qualquer rota vira 500. O erro completo (com traceback)
# vai para o log; o usuário recebe só uma mensagem genérica, sem detalhes
# internos (nome de tabela, usuário do banco, IP...). Fica registrado ANTES
# do CORS para a resposta de erro também receber os cabeçalhos de CORS.
@app.middleware("http")
async def erro_interno(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Erro não tratado em %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": MSG_ERRO_INTERNO})

# CORS: só os endereços do front-end podem chamar a API pelo navegador.
# ALLOWED_ORIGINS aceita vários endereços separados por vírgula.
ALLOWED_ORIGINS = [
    origem.strip().rstrip("/")
    for origem in os.getenv("ALLOWED_ORIGINS", "http://localhost:8080").split(",")
    if origem.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Deixa o front ler o WWW-Authenticate: é ele que separa o 401 de sessão
    # inválida/vencida (deps.usuario_atual) do 401 de "senha incorreta".
    expose_headers=["WWW-Authenticate"],
)

# Inclusão dos roteadores da aplicação
app.include_router(api_router)
