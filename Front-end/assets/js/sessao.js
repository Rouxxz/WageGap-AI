/*
  sessao.js — usuário e token de sessão salvos no navegador
  Usado pela tela de login e pelo dashboard.
  No login, carregue depois do config.js. No dashboard, vai no <head>, antes de
  tudo (não depende do config.js).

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

// ---- Proteção das páginas logadas (dashboard) ----

// Parâmetro na URL do login que faz aparecer o aviso "sua sessão expirou"
const SESSAO_EXPIRADA_PARAM = 'sessao=expirada';

let sessaoEncerrando = false;

// Apaga a sessão e volta para o login. Com expirada = true, o login mostra o aviso.
// replace(): o dashboard sai do histórico, então "voltar" não reabre a tela protegida.
function encerrarSessao(expirada){
  limparSessao();
  if(sessaoEncerrando) return;   // várias chamadas com 401 ao mesmo tempo: redireciona uma vez
  sessaoEncerrando = true;
  window.location.replace('login.html' + (expirada ? '?' + SESSAO_EXPIRADA_PARAM : ''));
}

// Chamada no <head> do dashboard, antes de qualquer outro script.
// Sem usuário E token salvos, a página nem aparece: vai direto para o login.
// Se sobrou só metade da sessão (ex.: token apagado), avisa que a sessão expirou.
function exigirSessao(){
  if(temSessao()) return true;

  const restoDeSessao = Boolean(getToken() || localStorage.getItem(SESSAO_USER_KEY));
  document.documentElement.style.visibility = 'hidden';   // não mostra o dashboard enquanto sai
  encerrarSessao(restoDeSessao);
  return false;
}
