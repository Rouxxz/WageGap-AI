/*
  comum.js — funções usadas por várias telas
  Usuário logado, aviso flutuante (toast), chamadas à API com o token (apiFetch, enviarJSON),
  formatação de números e criação de células/opções sem interpretar HTML.
*/

// ---- Usuário logado ----

// o back-end já devolveu o usuário como objeto e como lista
function getUsuario(){

  const userStorage = localStorage.getItem(SESSAO_USER_KEY);   // sessao.js
  if(!userStorage) return null;

  try{
    const user = JSON.parse(userStorage);
    return {
      id: user.id || user[0],
      nome: user.nome || user[1],
      email: user.email || user[2],
      // contas antigas (ou sessões salvas antes desta versão) não têm empresa
      razao_social: user.razao_social || null,
      cnpj: user.cnpj || null
    };
  } catch(e){
    return null;
  }

}


// ---- Toast ----

const toastEl = document.getElementById('toast');
let toastTimer = null;

function mostrarAviso(mensagem, erro = false){

  if(!toastEl) return;

  toastEl.textContent = mensagem;
  toastEl.classList.toggle('is-error', erro);
  toastEl.hidden = false;

  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toastEl.hidden = true;
  }, 3500);

}


// ---- Chamadas à API ----

// Promessa que nunca termina: usada quando a página já está indo para o login,
// para as telas não mostrarem um aviso de erro no meio do redirecionamento.
function aguardarRedirecionamento(){
  return new Promise(() => {});
}

// fetch com o token de sessão no cabeçalho Authorization.
// Toda chamada do dashboard à API passa por aqui (GET, envio de JSON, CSV),
// então o tratamento de sessão vencida fica só neste lugar:
//   - sem token salvo: nem chama a API, volta para o login;
//   - 401 da autenticação (token inválido, adulterado ou vencido): apaga a
//     sessão e volta para o login com o aviso de sessão expirada.
async function apiFetch(url, opcoes = {}){

  const token = getToken();   // sessao.js
  if(!token){
    encerrarSessao(true);     // sessao.js
    return aguardarRedirecionamento();
  }

  const headers = new Headers(opcoes.headers || {});
  headers.set('Authorization', `Bearer ${token}`);

  const resp = await fetch(url, { ...opcoes, headers });

  // Só o 401 do token traz "WWW-Authenticate: Bearer" (Back-end/src/routes/deps.py).
  // O 401 de "senha incorreta" (trocar senha, excluir conta) não traz: esse
  // continua indo para a tela, sem deslogar ninguém.
  if(resp.status === 401 && resp.headers.has('WWW-Authenticate')){
    encerrarSessao(true);
    return aguardarRedirecionamento();
  }

  return resp;

}


// lança erro com a mensagem que vier da API
async function enviarJSON(url, metodo, corpo){

  const resp = await apiFetch(url, {
    method: metodo,
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(corpo)
  });

  const data = await resp.json().catch(() => ({}));

  if(!resp.ok){
    throw new Error(data.detail || t('msg.genericError'));
  }

  return data;

}


// 48200 -> "48.200"
function formatarNumero(valor, casas = 0) {
    return Number(valor).toLocaleString('pt-BR', {
        minimumFractionDigits: casas,
        maximumFractionDigits: casas
    });
}


// textContent para não interpretar HTML vindo do banco
function criarCelula(texto, classe) {
    const td = document.createElement('td');
    if (classe) td.className = classe;
    td.textContent = texto;
    return td;
}


function adicionarOpcao(select, valor, texto) {
    const option = document.createElement('option');
    option.value = valor;
    option.textContent = texto;
    select.appendChild(option);
}
