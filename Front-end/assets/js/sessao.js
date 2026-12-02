/*
  sessao.js — usuário e token de sessão salvos no navegador
  Usado pela tela de login e pelo dashboard. Carregue depois do config.js.

  O token (JWT) vem da API no login (ou depois do código 2FA) e vai no
  cabeçalho "Authorization: Bearer <token>" de cada chamada (ver apiFetch,
  em dashboard/comum.js). É ele, e não o id do usuário, que diz à API quem
  está chamando.
*/

const SESSAO_USER_KEY = 'user';
const SESSAO_TOKEN_KEY = 'token';

function salvarSessao(user, token){
  localStorage.setItem(SESSAO_USER_KEY, JSON.stringify(user));
  localStorage.setItem(SESSAO_TOKEN_KEY, token);
}

function getToken(){
  return localStorage.getItem(SESSAO_TOKEN_KEY);
}

// sessões salvas antes do token (só "user") não contam como login
function temSessao(){
  return Boolean(getToken() && localStorage.getItem(SESSAO_USER_KEY));
}

function limparSessao(){
  localStorage.removeItem(SESSAO_USER_KEY);
  localStorage.removeItem(SESSAO_TOKEN_KEY);
}
