/* Camada de interação. Tudo que é dado já vem renderizado do servidor;
   aqui só tratamos hover dos gráficos e a troca de tema. */

(function () {
  "use strict";

  /* ---------- tema claro/escuro ---------- */
  var CHAVE_TEMA = "cf-tema";

  function aplicarTema(tema) {
    if (tema === "claro") {
      document.documentElement.setAttribute("data-tema", "claro");
    } else {
      document.documentElement.removeAttribute("data-tema");
    }
  }

  // Lido também por um script inline no <head>, pra não piscar o tema errado.
  aplicarTema(localStorage.getItem(CHAVE_TEMA));

  document.addEventListener("click", function (ev) {
    var botao = ev.target.closest("[data-alternar-tema]");
    if (!botao) return;
    var atual = document.documentElement.getAttribute("data-tema") === "claro" ? "claro" : "escuro";
    var novo = atual === "claro" ? "escuro" : "claro";
    localStorage.setItem(CHAVE_TEMA, novo);
    aplicarTema(novo);
  });

  /* ---------- tooltip ---------- */
  var tooltip = document.createElement("div");
  tooltip.className = "tooltip";
  tooltip.setAttribute("role", "status");
  document.body.appendChild(tooltip);

  var alvoAtual = null;

  function posicionar(ev) {
    var margem = 14;
    var caixa = tooltip.getBoundingClientRect();
    var x = ev.clientX + margem;
    var y = ev.clientY - caixa.height - 10;

    if (x + caixa.width > window.innerWidth - 8) {
      x = ev.clientX - caixa.width - margem;
    }
    if (y < 8) {
      y = ev.clientY + margem + 6;
    }
    tooltip.style.left = Math.max(8, x) + "px";
    tooltip.style.top = y + "px";
  }

  document.addEventListener("mouseover", function (ev) {
    var alvo = ev.target.closest("[data-tip]");
    if (!alvo || alvo === alvoAtual) return;
    alvoAtual = alvo;
    tooltip.textContent = alvo.getAttribute("data-tip");
    tooltip.classList.add("visivel");
    posicionar(ev);
  });

  document.addEventListener("mousemove", function (ev) {
    if (alvoAtual) posicionar(ev);
  });

  document.addEventListener("mouseout", function (ev) {
    if (!alvoAtual) return;
    if (ev.relatedTarget && ev.relatedTarget.closest && ev.relatedTarget.closest("[data-tip]") === alvoAtual) return;
    alvoAtual = null;
    tooltip.classList.remove("visivel");
  });

  document.addEventListener("scroll", function () {
    if (!alvoAtual) return;
    alvoAtual = null;
    tooltip.classList.remove("visivel");
  }, true);

  /* ---------- confirmação de exclusão ---------- */
  document.addEventListener("submit", function (ev) {
    var form = ev.target;
    var msg = form.getAttribute("data-confirmar");
    if (msg && !window.confirm(msg)) {
      ev.preventDefault();
    }
  });

  /* ---------- atalho de teclado pro lançamento rápido ---------- */
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "/" || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    var ativo = document.activeElement;
    var digitando = ativo && (ativo.tagName === "INPUT" || ativo.tagName === "TEXTAREA" ||
                              ativo.tagName === "SELECT" || ativo.isContentEditable);
    if (digitando) return;
    var campo = document.getElementById("rapido-texto");
    if (!campo) return;
    ev.preventDefault();
    campo.focus();
  });

  /* ---------- limpa o parâmetro de aviso da URL ---------- */
  if (window.history.replaceState && /[?&](ok_rapido|erro_rapido)=/.test(location.search)) {
    var url = new URL(location.href);
    url.searchParams.delete("ok_rapido");
    url.searchParams.delete("erro_rapido");
    window.history.replaceState({}, "", url.pathname + (url.search || "") + url.hash);
  }

  /* ---------- categorias dependentes do tipo ---------- */
  var seletorTipo = document.querySelector("[data-tipo-transacao]");
  if (seletorTipo) {
    var seletorCategoria = document.querySelector("[data-categoria-transacao]");
    var receita = JSON.parse(seletorTipo.getAttribute("data-cats-receita") || "[]");
    var despesa = JSON.parse(seletorTipo.getAttribute("data-cats-despesa") || "[]");

    seletorTipo.addEventListener("change", function () {
      var lista = seletorTipo.value === "receita" ? receita : despesa;
      seletorCategoria.innerHTML = lista
        .map(function (c) { return '<option value="' + c + '">' + c + "</option>"; })
        .join("");
    });
  }
})();
