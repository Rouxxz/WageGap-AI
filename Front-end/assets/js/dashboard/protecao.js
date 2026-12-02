/*
  protecao.js — barra quem abre o dashboard sem estar logado.
  Carregado no <head> do dashboard.html, logo depois do sessao.js e antes de
  qualquer outro script: sem usuário e token salvos, vai para o login antes
  de a tela aparecer ou de alguma chamada à API sair.

  Token salvo mas inválido ou vencido só a API sabe dizer: nesse caso a
  primeira chamada responde 401 e o apiFetch (comum.js) leva ao login.
*/
exigirSessao();   // sessao.js
