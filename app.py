"""
app.py

Hub de Inovação
Interface Streamlit sobre a base de dados criada por database_and_scraper.py.

Execução local:   streamlit run app.py
Sem APIs de inteligência artificial: toda a seleção é feita por regras e palavras-chave.
"""

from __future__ import annotations

import base64
import html
import re
import threading
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

import streamlit as st
import streamlit.components.v1 as components

from database_and_scraper import (
    DB_PATH,
    FONTES,
    FUSO_LISBOA,
    ultimo_horario_recolha,
    ORDEM_CATEGORIAS,
    actualizar_base_dados,
    contar_por_fonte,
    criar_base_dados,
    preencher_imagens_pendentes,
    listar_categorias,
    listar_noticias,
    obter_meta,
)

# ---------------------------------------------------------------------------
# Configuração da página (tem de ser o primeiro comando Streamlit)
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Hub de Inovação",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="auto",
)

NOTICIAS_POR_PAGINA = 20
# A recolha é feita pelo GitHub às horas de HORAS_RECOLHA. Se, passada esta margem, ainda não tiver chegado,
# a própria aplicação recolhe as notícias na primeira visita.
MARGEM_RECOLHA_GITHUB = timedelta(minutes=50)

OPCOES_PERIODO = {
    "Todo o período": None,
    "Últimas 24 horas": timedelta(hours=24),
    "Últimos 7 dias": timedelta(days=7),
    "Últimos 30 dias": timedelta(days=30),
    "Intervalo de datas": "intervalo",
}
PERIODO_INTERVALO = "Intervalo de datas"
OPCOES_ORDEM = {
    "Mais recentes": "recentes",
    "Mais antigas": "antigas",
    "Fonte (A-Z)": "fonte",
}

# Categorias por ordem de importância nos filtros do topo; as restantes seguem a ordem da base de dados.
ORDEM_FILTRO_TOPO = [
    "5G e 6G", "Inteligência Artificial", "Agentes de IA", "Drones", "Carros",
    "Cloud", "Data Centers",
]

# Matiz (0 a 360) de cada categoria, usado nas etiquetas.
MATIZ_CATEGORIA = {
    "Outras - Telecomunicações": 205,
    "Espaço": 130,
    "5G e 6G": 165,
    "Inteligência Artificial": 280,
    "Agentes de IA": 325,
    "Carros": 45,
    "Cloud": 225,
    "Data Centers": 190,
    "Quântica": 255,
    "Cabos Submarinos": 15,
    "Drones": 85,
}

ESTILO = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;600;700&display=swap');
.block-container { padding-top: .4rem !important; padding-left: 2rem !important; padding-right: 2rem !important; max-width: none; }
/* O cabeçalho ocupa toda a largura; o resto (categorias, notícias, paginação) mantém a largura de leitura de 1100 px,
   alinhado à esquerda com o logótipo */
.block-container > [data-testid="stVerticalBlock"] > :not(:has(> .st-key-hub_cab)) { width: 100%; max-width: 1100px; margin-left: 0; margin-right: auto; }
.st-key-hub_aviso { padding: .7rem 1rem; border-radius: 10px; background: rgba(14,124,155,.08); border: 1px solid rgba(14,124,155,.25); }
/* Cabeçalho do Streamlit transparente e sem ocupar espaço; só os botões (menu, barra lateral) ficam ativos */
[data-testid="stHeader"] { background: transparent !important; pointer-events: none; }
[data-testid="stHeader"] button { pointer-events: auto; }
[data-testid="stToolbar"] button { background: rgba(255,255,255,.92); border-radius: 8px; }
[data-testid="stAppDeployButton"] { display: none; }
.hub-titulo, .hub-info, .nc, .pag-info { font-family: "Schibsted Grotesk", "Source Sans Pro", sans-serif; }
.hub-titulo { font-size: 1.9rem; font-weight: 700; line-height: 1.15; letter-spacing: -.02em; margin: 0 0 .5rem; padding: 0; text-align: left; }
.hub-titulo { display: flex; align-items: center; gap: 1.1rem; }
.hub-logo { height: 6.5rem; width: auto; flex: none; margin-right: 1.2rem !important; }
.hub-info { font-size: .74rem; color: rgba(49,51,63,.6); margin: .5rem 0 .1rem; }
/* Com a barra lateral fechada, o botão de a abrir fica à esquerda: a página afasta-se para não ficar por baixo */
@media (min-width: 641px) { .stApp:has([data-testid="stExpandSidebarButton"]) .block-container { padding-left: 4.2rem !important; } }
@media (max-width: 640px) { .stApp:has([data-testid="stExpandSidebarButton"]) .hub-titulo { margin-left: 2.7rem; } }

/* Menu da barra lateral com os símbolos habituais nas apps de telemóvel: ☰ para abrir e ✕ para fechar */
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"] button {
  position: relative; width: 2.5rem; height: 2.5rem; border-radius: 10px; }
[data-testid="stExpandSidebarButton"] { background: #fff; box-shadow: 0 1px 4px rgba(0,0,0,.18); }
[data-testid="stExpandSidebarButton"] > *, [data-testid="stSidebarCollapseButton"] button > * { display: none !important; }
[data-testid="stExpandSidebarButton"]::before, [data-testid="stSidebarCollapseButton"] button::before {
  content: ""; position: absolute; inset: 0; margin: auto; width: 1.55rem; height: 1.55rem; background-color: #31333F;
  -webkit-mask: var(--ic-menu) center / contain no-repeat; mask: var(--ic-menu) center / contain no-repeat; }
[data-testid="stSidebarCollapseButton"] button::before { -webkit-mask-image: var(--ic-fechar); mask-image: var(--ic-fechar); }
:root {
  --ic-menu: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M3 18h18v-2H3v2zm0-5h18v-2H3v2zm0-7v2h18V6H3z'/></svg>");
  --ic-fechar: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z'/></svg>");
  --ic-copiar: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M16 1H4c-1.1 0-2 .9-2 2v14h2V3h12V1zm3 4H8c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h11c1.1 0 2-.9 2-2V7c0-1.1-.9-2-2-2zm0 16H8V7h11v14z'/></svg>");
  --ic-visto: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M9 16.17 4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z'/></svg>");
}

/* Filtro de categorias: etiquetas em retângulo, como as dos cartões; várias podem estar ativas */
[class*="st-key-f_categorias"] { margin-bottom: .2rem; }
[class*="st-key-f_categorias"] button { font-family: "Schibsted Grotesk", "Source Sans Pro", sans-serif; font-size: .8rem !important;
  font-weight: 600; line-height: 1.3; min-height: 0; height: auto !important; padding: .2rem .65rem; border-radius: 5px !important;
  border: 1px solid rgba(49,51,63,.25); background: #fff; color: #31333F; }
[class*="st-key-f_categorias"] button p { font-size: .8rem !important; font-weight: 600; line-height: 1.3; margin: 0; }
[class*="st-key-f_categorias"] button:hover { border-color: rgba(60,64,67,.55); background: #f3f4f6; }
/* Selecionada: cinzento ligeiramente mais escuro (aria-pressed é o atributo padrão; os outros são alternativas de versões do Streamlit) */
[class*="st-key-f_categorias"] button[aria-pressed="true"], [class*="st-key-f_categorias"] button[aria-checked="true"],
[class*="st-key-f_categorias"] button[data-selected="true"], [class*="st-key-f_categorias"] button[data-testid="stBaseButton-pillsActive"] {
  background: #dfe2e6 !important; border-color: rgba(60,64,67,.5) !important; color: #1d2430 !important;
  box-shadow: inset 0 1px 3px rgba(60,64,67,.22) !important; }
[class*="st-key-f_categorias"] button[aria-pressed="true"] p, [class*="st-key-f_categorias"] button[aria-checked="true"] p,
[class*="st-key-f_categorias"] button[data-selected="true"] p, [class*="st-key-f_categorias"] button[data-testid="stBaseButton-pillsActive"] p { color: #1d2430 !important; }

/* Notícia: texto à esquerda, imagem à direita, dentro de um cartão com sombra leve */
.nc { display: flex; gap: 1.4rem; padding: 1rem 1.15rem; margin: .75rem 0; background: #fff; border-radius: 10px; position: relative;
      border: 1px solid rgba(49,51,63,.10); box-shadow: 0 1px 2px rgba(60,64,67,.16), 0 3px 9px rgba(60,64,67,.17);
      transition: background-color .22s ease, box-shadow .22s ease, transform .22s ease, border-color .22s ease; }
/* Hover/foco: o cartão inteiro (título, resumo, fonte, data e imagem) fica cinzento-claro e ligeiramente elevado.
   transform não altera o espaço ocupado, por isso os outros cartões não se mexem. */
.nc:hover, .nc:has(a:focus-visible) { background: #eceef1; border-color: rgba(49,51,63,.18); transform: translateY(-2px); z-index: 20;
      box-shadow: 0 2px 4px rgba(60,64,67,.24), 0 10px 26px rgba(60,64,67,.30); }
@media (prefers-reduced-motion: reduce) { .nc { transition: none; } .nc:hover, .nc:has(a:focus-visible) { transform: none; } }
.nc a:focus-visible, .pv-btn:focus-visible { outline: 2px solid #0E7C9B; outline-offset: 2px; border-radius: 3px; }

/* Pré-visualização alargada: abre ao passar o cursor no título, ao focar com o teclado ou ao tocar no botão ▾ */
.pv { position: relative; display: inline-block; max-width: 100%; }
.pv-btn { display: none; align-items: center; justify-content: center; width: 1.6rem; height: 1.6rem; margin-left: .25rem; padding: 0;
          vertical-align: middle; border: 1px solid rgba(49,51,63,.22); border-radius: 50%; background: #fff; color: #4b5565;
          font-size: .8rem; line-height: 1; cursor: pointer; }
.pv-caixa { position: absolute; left: -.5rem; top: calc(100% + .4rem); z-index: 60; box-sizing: border-box;
            width: min(46rem, calc(100vw - 3.5rem)); max-height: min(27rem, 70vh); overflow-y: auto; overscroll-behavior: contain;
            padding: 1.05rem 1.3rem 1rem; background: #fff; color: #2a3140; text-align: left; letter-spacing: 0;
            font: 400 .93rem/1.62 "Source Sans Pro", sans-serif; border: 1px solid rgba(49,51,63,.14); border-radius: 12px;
            box-shadow: 0 14px 44px rgba(30,36,48,.24), 0 2px 8px rgba(30,36,48,.10);
            opacity: 0; visibility: hidden; transform: translateY(6px);
            transition: opacity .2s ease .12s, transform .2s ease .12s, visibility 0s linear .34s; }
/* Ponte invisível entre o título e a caixa (fica no .pv, que não corta; dentro da caixa seria cortada pelo scroll).
   Só recebe o rato depois de o título ter hover, para não abrir a caixa ao passar na linha por baixo do título. */
.pv::after { content: ""; position: absolute; left: -.5rem; top: 100%; height: .7rem; pointer-events: none;
             width: min(46rem, calc(100vw - 3.5rem)); }
.pv:hover::after { pointer-events: auto; }
/* Sem espaço por baixo (portáteis, título perto do fundo do ecrã): a caixa abre para cima. Classe posta pelo JS. */
.pv-caixa.sobe { top: auto; bottom: calc(100% + .4rem); }
.pv:has(.pv-caixa.sobe)::after { top: auto; bottom: 100%; }
.pv:hover .pv-caixa, .pv a:focus-visible ~ .pv-caixa, .pv.aberta .pv-caixa { opacity: 1; visibility: visible; transform: none; pointer-events: auto;
            transition: opacity .2s ease .14s, transform .2s ease .14s, visibility 0s linear .14s; }
.pv-cab { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem .7rem; margin: 0 0 .65rem; font-size: .76rem; color: rgba(49,51,63,.7); }
.pv-tipo { font-weight: 600; padding: 2px 8px; border-radius: 4px; border: 1px solid rgba(49,51,63,.25); color: #3b4350; background: #f3f4f6; }
.pv-tipo.integral, .pv-tipo.excerto { color: #1d6b3b; border-color: rgba(46,158,91,.5); background: rgba(46,158,91,.1); }
.pv-cab strong { color: #31333F; font-weight: 600; }
.pv-corpo p { margin: 0 0 .8rem; }
.pv-vazio { margin: 0 0 .8rem; color: rgba(49,51,63,.7); font-style: italic; }
.pv-rodape { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .6rem; margin-top: .3rem;
             padding-top: .7rem; border-top: 1px solid rgba(49,51,63,.12); }
.pv-nota { flex: 1 1 14rem; font-size: .72rem; line-height: 1.4; color: rgba(49,51,63,.62); }
.nc .pv-caixa a.pv-ler, .nc .pv-caixa a.pv-ler:visited { flex: none; display: inline-block; padding: .4rem .9rem; border-radius: 7px; background: #0E7C9B;
             color: #fff !important; font-size: .85rem; font-weight: 600; text-decoration: none !important; }
.nc .pv-caixa a.pv-ler:hover { background: #0b6a85; }
@media (hover: none) {
  .pv-btn { display: inline-flex; }
  .pv:not(.aberta) .pv-caixa { opacity: 0; visibility: hidden; pointer-events: none; }
}
.nc-texto { flex: 1; min-width: 0; }
.nc-topo { display: flex; flex-wrap: wrap; gap: .35rem; }
.badge, .chip { display: inline-block; font-size: .74rem; padding: 2px 8px; border-radius: 4px; line-height: 1.5; }
.badge { font-weight: 600; color: hsl(var(--h), 70%, 26%); background: hsla(var(--h), 70%, 45%, .14);
         border: 1px solid hsla(var(--h), 60%, 40%, .35); }
.chip { font-weight: 500; color: rgba(49,51,63,.72); border: 1px solid rgba(49,51,63,.22); }
.nc-titulo { display: flex; align-items: flex-start; justify-content: space-between; gap: .6rem;
             font-size: 1.16rem; font-weight: 600; line-height: 1.32; letter-spacing: -.01em; margin: .5rem 0 .2rem; }
.nc-titulo a:first-child { min-width: 0; }
/* Botão para copiar a ligação da notícia (dois retângulos sobrepostos) */
.copiar { flex: none; width: 1.7rem; height: 1.7rem; margin: -.15rem -.2rem 0 0; border-radius: 6px; cursor: pointer;
          position: relative; color: #6b7686; }
.copiar::before { content: ""; position: absolute; inset: 0; margin: auto; width: 1.05rem; height: 1.05rem; background-color: currentColor;
                  -webkit-mask: var(--ic-copiar) center / contain no-repeat; mask: var(--ic-copiar) center / contain no-repeat; }
.copiar:hover, .copiar:focus-visible { background: rgba(14,124,155,.1); color: #0E7C9B; outline: none; }
.copiar.ok { color: #2e9e5b; }
.copiar.ok::before { -webkit-mask-image: var(--ic-visto); mask-image: var(--ic-visto); }
.nc-titulo a { color: #1d2430 !important; text-decoration: underline !important; text-decoration-color: transparent !important;
               text-decoration-thickness: 1.5px !important; text-underline-offset: 3px; }
.nc-titulo a:hover { text-decoration-color: currentColor !important; }
/* Artigos já abertos: sublinhados e em tom mais claro */
.nc-titulo a:visited { color: #5a6577 !important; text-decoration-color: #0E7C9B !important; }
.nc-resumo { font-family: "Source Sans Pro", sans-serif; font-size: .88rem; line-height: 1.5; color: rgba(49,51,63,.85);
             margin: .2rem 0 0; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.nc-meta { font-size: .72rem; color: rgba(49,51,63,.6); margin-top: .5rem; }
.nc-meta strong { color: #31333F; font-weight: 600; margin-right: .6rem; }
.nc-img { flex: none; width: 208px; height: 128px; border-radius: 8px; overflow: hidden; position: relative;
          display: flex; align-items: center; justify-content: center; text-align: center; padding: .5rem;
          background: hsla(var(--h), 55%, 50%, .13); font-size: 1.35rem; font-weight: 700; letter-spacing: -.02em; line-height: 1.1; }
.nc a.nc-img, .nc a.nc-img:visited { color: hsla(var(--h), 55%, 32%, .8) !important; text-decoration: none !important; }
.nc-img img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; margin: 0; }
@media (max-width: 640px) {
  .pv { position: static; }
  .pv-caixa { left: .6rem; right: .6rem; top: auto; width: auto; max-height: 60vh; margin-top: .45rem; padding: .9rem 1rem; font-size: .9rem; }
  .block-container { padding: .7rem .75rem 3rem !important; }
  .hub-titulo { font-size: 1.4rem !important; white-space: nowrap; }
  .hub-logo { height: 4.5rem; margin-right: .8rem !important; }
  .nc { gap: .75rem; padding: .8rem .85rem; margin: .55rem 0; }
  .nc-img { width: 84px; height: 84px; font-size: .78rem; }
  .nc-titulo { font-size: 1rem; }
  .nc-resumo { font-size: .82rem; -webkit-line-clamp: 2; }
  [class*="st-key-f_categorias"] button { padding: .15rem .5rem; }
  [class*="st-key-f_categorias"] button p { font-size: .74rem !important; }
  [class*="st-key-pag_"] button { min-width: 2.2rem; padding: 0 .35rem; }
}

/* Paginação */
.pag-info { text-align: center; font-size: .82rem; color: rgba(49,51,63,.6); margin-top: 1.4rem; }
[class*="st-key-pag_"] button { min-width: 2.6rem; }

.est-linha { display: flex; justify-content: space-between; font-size: .86rem; margin-top: .45rem; }
.est-barra { height: 5px; border-radius: 3px; background: rgba(128,128,128,.22); overflow: hidden; margin-top: 3px; }
.est-barra i { display: block; height: 100%; background: #0E7C9B; border-radius: 3px; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: .45rem; }
.dot.ok { background: #2e9e5b; } .dot.falha { background: #d64545; }
.fonte-linha { font-size: .84rem; line-height: 1.5; margin-bottom: .45rem; }
.fonte-linha small { opacity: .7; display: block; margin-left: 1.15rem; }
.rodape { font-size: .8rem; opacity: .7; margin-top: 2rem; line-height: 1.6; }
.st-key-btn_atualizar button { font-weight: 650; padding: .35rem 1.1rem; white-space: nowrap; }

/* Cabeçalho: título à esquerda, pesquisa ao centro, estado e botão à direita */
.st-key-hub_cab { padding: .2rem 0 .55rem; margin-bottom: .35rem; border-bottom: 1px solid rgba(49,51,63,.12); }
.st-key-hub_cab .hub-titulo { margin: 0; padding: 0 !important; white-space: nowrap; }
.st-key-hub_cab [data-testid="stMarkdownContainer"]:has(.hub-titulo) { margin-bottom: 0; }
.st-key-hub_cab [data-testid="stTextInput"] input { border-radius: 10px; padding: .6rem .9rem; }
.hub-estado { font-size: .8rem; color: rgba(49,51,63,.62); white-space: nowrap; }
.st-key-hub_cab { flex-wrap: wrap; row-gap: .6rem; container-type: inline-size; container-name: hubcab; }
/* Linha central comum: cada elemento (logótipo, título, pesquisa, hora, botão) fica centrado na mesma linha horizontal,
   independentemente da altura de cada um. As margens e os espaços dos invólucros do Streamlit não entram no cálculo. */
.st-key-hub_cab, .st-key-hub_cab_dir { align-items: center !important; }
.st-key-hub_cab > *, .st-key-hub_cab_dir > * { align-self: center !important; }
.st-key-hub_cab > [data-testid="stLayoutWrapper"], .st-key-hub_cab_dir > [data-testid="stLayoutWrapper"],
.st-key-hub_cab [data-testid="stElementContainer"], .st-key-hub_cab_dir [data-testid="stElementContainer"] { margin-top: 0 !important; margin-bottom: 0 !important; }
/* A pesquisa fica a meia distância, em altura, entre o título e a linha «Atualizado». Os valores foram medidos:
   o rótulo oculto do campo desloca o centro visível ~0,5 px por cada 1 px de margem acrescentada. */
.st-key-hub_cab > .st-key-f_pesquisa { flex: 1 1 14rem; min-width: 14rem; max-width: 36rem; margin: 0 auto; }
.st-key-hub_cab > .st-key-f_pesquisa [data-testid="stWidgetLabel"] { display: none; }
.st-key-hub_cab_dir { flex-wrap: nowrap; }
.st-key-hub_cab .hub-titulo { width: max-content; max-width: 100%; }
/* Ícone de ligação que o Streamlit junta aos títulos: ocupa espaço entre o título e a pesquisa */
.st-key-hub_cab .hub-titulo [data-testid="stHeaderActionElements"] { display: none !important; }
.st-key-hub_cab_dir [data-testid="stMarkdown"], .st-key-hub_cab_dir [data-testid="stMarkdownContainer"] { height: auto !important; margin: 0 !important; }
.st-key-hub_cab_dir .hub-estado { line-height: 1.3; margin: 0; }
/* O grupo da direita (hora e botão) é envolvido pelo Streamlit num stLayoutWrapper: é esse o elemento que se posiciona */
/* Margens automáticas dos dois lados da pesquisa: fica centrada, na horizontal, entre o título e a hora */
.st-key-hub_cab > [data-testid="stLayoutWrapper"]:has(.st-key-hub_cab_dir) { margin-left: 0; }
/* Largura média (portáteis com a barra lateral aberta): a hora passa para baixo do botão, a pesquisa ganha espaço */
@container hubcab (max-width: 1120px) {
  .st-key-hub_cab_dir { flex-direction: column-reverse; align-items: flex-end !important; gap: .2rem !important; }
  .st-key-hub_cab_dir .hub-estado { font-size: .74rem; }
  .st-key-hub_cab > .st-key-f_pesquisa { margin-top: 11px; }
  /* Com a hora por baixo do botão, a pesquisa desce um pouco: fica a meia distância entre o título e a hora */
}
/* Largura reduzida (portáteis pequenos, tablets): título e botão na primeira linha, pesquisa na segunda */
@container hubcab (max-width: 880px) {
  .st-key-hub_cab > .st-key-f_pesquisa { order: 2; flex-basis: 100%; min-width: 0; max-width: none; margin: 0; }
  .st-key-hub_cab > [data-testid="stLayoutWrapper"]:has(.st-key-hub_cab_dir) { margin-left: auto; }
}
/* Telemóveis: título, depois a pesquisa, depois a hora (à esquerda) e o botão (à direita) */
@container hubcab (max-width: 760px) {
  .st-key-hub_cab > [data-testid="stLayoutWrapper"]:has(.st-key-hub_cab_dir) { order: 3; flex-basis: 100%; margin-left: 0; }
  .st-key-hub_cab_dir { width: 100% !important; flex-direction: row; align-items: center !important;
                        justify-content: space-between !important; gap: .6rem !important; }
}
.est-final { height: .6rem; }
.rodape-nota { font-size: .75rem; color: #6b7280; line-height: 1.5; margin-top: 1.6rem; }
.rodape-autor { font-family: "Schibsted Grotesk", "Source Sans Pro", sans-serif; font-size: .78rem; font-weight: 600;
  color: rgba(49,51,63,.7); text-align: right; border-top: 1px solid rgba(49,51,63,.15); margin-top: .9rem; padding-top: .55rem; }
</style>
"""


# Modo escuro. As regras escritas uma só vez são usadas de duas formas: quando o JS deteta o tema do Streamlit
# (html[data-hub-tema="escuro"], cobre também a escolha manual no menu) e, antes de o JS correr, pela preferência do sistema.
REGRAS_ESCURO = """
%T% { color-scheme: dark; }
%T% .hub-info, %T% .pag-info, %T% .nc-meta { color: rgba(226,230,238,.66); }
%T% .nc-meta strong { color: #e8ebf1; }
%T% .nc { background: #1d222d; border-color: rgba(255,255,255,.09);
          box-shadow: 0 1px 2px rgba(0,0,0,.5), 0 3px 10px rgba(0,0,0,.4); }
%T% .nc:hover, %T% .nc:has(a:focus-visible) { background: #2a3142; border-color: rgba(255,255,255,.18);
          box-shadow: 0 2px 4px rgba(0,0,0,.55), 0 10px 26px rgba(0,0,0,.6); }
%T% .nc-titulo a { color: #f1f3f8 !important; }
%T% .nc-titulo a:visited { color: #aab3c4 !important; }
%T% .nc-resumo { color: rgba(226,230,238,.84); }
%T% .chip { color: rgba(226,230,238,.78); border-color: rgba(255,255,255,.24); }
%T% .badge { color: hsl(var(--h), 75%, 80%); background: hsla(var(--h), 60%, 55%, .2); border-color: hsla(var(--h), 55%, 65%, .5); }
%T% .nc-img { background: hsla(var(--h), 45%, 55%, .2); }
%T% .nc a.nc-img, %T% .nc a.nc-img:visited { color: hsla(var(--h), 70%, 82%, .9) !important; }
%T% .copiar { color: #a3adbf; }
%T% .copiar:hover, %T% .copiar:focus-visible { background: rgba(80,190,220,.16); color: #5cc3de; }
%T% .pv-btn { background: #2a3142; border-color: rgba(255,255,255,.25); color: #dfe4ec; }
%T% .pv-caixa { background: #252b3a; color: #e1e5ee; border-color: rgba(255,255,255,.14);
                box-shadow: 0 14px 44px rgba(0,0,0,.65), 0 2px 8px rgba(0,0,0,.4); }
%T% .pv-cab { color: rgba(226,230,238,.72); }
%T% .pv-cab strong { color: #f1f3f8; }
%T% .pv-tipo { color: #d5dae4; background: #323a4e; border-color: rgba(255,255,255,.25); }
%T% .pv-tipo.integral, %T% .pv-tipo.excerto { color: #8be0ab; border-color: rgba(110,210,150,.5); background: rgba(70,180,110,.16); }
%T% .pv-vazio, %T% .pv-nota { color: rgba(226,230,238,.7); }
%T% .pv-rodape { border-top-color: rgba(255,255,255,.14); }
%T% [class*="st-key-f_categorias"] button { background: #1d222d; color: #e8ebf1; border-color: rgba(255,255,255,.28); }
%T% [class*="st-key-f_categorias"] button:hover { background: #2a3142; border-color: rgba(255,255,255,.5); }
%T% [class*="st-key-f_categorias"] button p { color: #e8ebf1; }
%T% [class*="st-key-f_categorias"] button[aria-pressed="true"], %T% [class*="st-key-f_categorias"] button[aria-checked="true"],
%T% [class*="st-key-f_categorias"] button[data-selected="true"], %T% [class*="st-key-f_categorias"] button[data-testid="stBaseButton-pillsActive"] {
  background: #3a4358 !important; border-color: rgba(255,255,255,.55) !important; color: #fff !important;
  box-shadow: inset 0 1px 3px rgba(0,0,0,.5) !important; }
%T% [class*="st-key-f_categorias"] button[aria-pressed="true"] p, %T% [class*="st-key-f_categorias"] button[aria-checked="true"] p,
%T% [class*="st-key-f_categorias"] button[data-selected="true"] p, %T% [class*="st-key-f_categorias"] button[data-testid="stBaseButton-pillsActive"] p { color: #fff !important; }
%T% [data-testid="stExpandSidebarButton"] { background: #1d222d; box-shadow: 0 1px 4px rgba(0,0,0,.6); }
%T% [data-testid="stExpandSidebarButton"]::before, %T% [data-testid="stSidebarCollapseButton"] button::before { background-color: #e8ebf1; }
%T% [data-testid="stToolbar"] button { background: rgba(29,34,45,.92); }
%T% .hub-estado { color: rgba(226,230,238,.66); }
%T% .st-key-hub_cab { border-bottom-color: rgba(255,255,255,.12); }
%T% .st-key-hub_aviso { background: rgba(80,190,220,.1); border-color: rgba(80,190,220,.3); }
%T% .rodape-nota { color: rgba(226,230,238,.62); }
%T% .rodape-autor { color: rgba(226,230,238,.72); border-top-color: rgba(255,255,255,.16); }
"""
ESTILO = ESTILO.replace("</style>", (
    REGRAS_ESCURO.replace("%T%", 'html[data-hub-tema="escuro"]')
    + "@media (prefers-color-scheme: dark) {" + REGRAS_ESCURO.replace("%T%", "html:not([data-hub-tema])") + "}"
    + "</style>"))

# O Streamlit não executa JavaScript em st.markdown. Este script corre num componente e instala, uma só vez,
# um ouvinte de cliques na página principal: ao clicar em .copiar, copia a ligação do título do cartão.
SCRIPT_COPIAR = """
<script>
(function () {
  var pai = window.parent;
  if (pai.__hubInterac) return;
  var instalar = function () {
    if (window.__hubInterac) return;
    window.__hubInterac = true;
    function copiar(texto) {
      if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(texto);
      return new Promise(function (ok, falha) {
        var t = document.createElement('textarea');
        t.value = texto; t.style.position = 'fixed'; t.style.opacity = '0';
        document.body.appendChild(t); t.select();
        try { document.execCommand('copy') ? ok() : falha(); } catch (e) { falha(e); }
        document.body.removeChild(t);
      });
    }
    function acionar(el) {
      var cartao = el.closest('.nc');
      var a = cartao && cartao.querySelector('.nc-titulo a');
      if (!a) return;
      copiar(a.getAttribute('href')).then(function () {
        el.classList.add('ok'); el.title = 'Ligação copiada';
        setTimeout(function () { el.classList.remove('ok'); el.title = 'Copiar ligação'; }, 1600);
      }, function () {});
    }
    document.addEventListener('click', function (e) {
      var el = e.target.closest && e.target.closest('.copiar');
      if (el) { e.preventDefault(); acionar(el); }
    });
    document.addEventListener('keydown', function (e) {
      var el = e.target.closest && e.target.closest('.copiar');
      if (el && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); acionar(el); }
    });
    // Tema: lê a cor de fundo real da app (segue o sistema e também a escolha manual no menu do Streamlit).
    function detetarTema() {
      var alvos = [document.querySelector('.stApp'), document.body];
      for (var i = 0; i < alvos.length; i++) {
        if (!alvos[i]) continue;
        var m = (getComputedStyle(alvos[i]).backgroundColor || '').match(/[0-9.]+/g);
        if (m && m.length >= 3 && (m.length < 4 || parseFloat(m[3]) > 0.5)) {
          var lum = 0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2];
          var tema = lum < 128 ? 'escuro' : 'claro';
          if (document.documentElement.getAttribute('data-hub-tema') !== tema) document.documentElement.setAttribute('data-hub-tema', tema);
          return;
        }
      }
    }
    detetarTema(); setInterval(detetarTema, 1200);
    if (window.matchMedia) { try { window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', detetarTema); } catch (e) {} }
    function posicionar(pv) {
      var caixa = pv.querySelector('.pv-caixa');
      if (!caixa || window.innerWidth <= 640) return;
      caixa.classList.remove('sobe'); caixa.style.maxHeight = '';
      var r = pv.getBoundingClientRect(), h = caixa.offsetHeight, folga = 14;
      var abaixo = window.innerHeight - r.bottom - folga, acima = r.top - folga;
      if (h > abaixo && acima > abaixo) { caixa.classList.add('sobe'); abaixo = acima; }
      if (h > abaixo) caixa.style.maxHeight = Math.max(160, abaixo - 8) + 'px';
    }
    // O lado (cima/baixo) decide-se uma só vez por abertura e fica fixo até a caixa fechar, senão trocava a meio do movimento.
    document.addEventListener('mouseover', function (e) {
      var pv = e.target.closest && e.target.closest('.pv');
      if (!pv) return;
      clearTimeout(pv.__fecha);
      if (!pv.__aberto) { pv.__aberto = true; posicionar(pv); }
    });
    document.addEventListener('mouseout', function (e) {
      var pv = e.target.closest && e.target.closest('.pv');
      if (!pv || (e.relatedTarget && pv.contains(e.relatedTarget))) return;
      pv.__fecha = setTimeout(function () { pv.__aberto = false; }, 500);
    });
    document.addEventListener('focusin', function (e) {
      var pv = e.target.closest && e.target.closest('.pv');
      if (pv && !pv.__aberto) { pv.__aberto = true; posicionar(pv); }
    });
    document.addEventListener('focusout', function (e) {
      var pv = e.target.closest && e.target.closest('.pv');
      if (pv) pv.__aberto = false;
    });
    function fechar(pv) {
      pv.classList.remove('aberta');
      var b = pv.querySelector('.pv-btn'); if (b) b.setAttribute('aria-expanded', 'false');
    }
    document.addEventListener('click', function (e) {
      var botao = e.target.closest && e.target.closest('.pv-btn');
      var abertas = document.querySelectorAll('.pv.aberta');
      if (botao) {
        e.preventDefault();
        var pv = botao.closest('.pv');
        var abrir = !pv.classList.contains('aberta');
        abertas.forEach(fechar);
        if (abrir) { pv.classList.add('aberta'); botao.setAttribute('aria-expanded', 'true'); }
        return;
      }
      if (!(e.target.closest && e.target.closest('.pv-caixa'))) abertas.forEach(fechar);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      document.querySelectorAll('.pv.aberta').forEach(fechar);
      var ativo = document.activeElement;
      if (ativo && ativo.closest && ativo.closest('.pv') && ativo.blur) ativo.blur();
    });
  };
  var s = pai.document.createElement('script');
  s.textContent = '(' + instalar.toString() + ')();';
  pai.document.head.appendChild(s);
  pai.__hubInterac = true;
})();
</script>
"""

# ---------------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------------


def executar_script(codigo_html: str) -> None:
    """Corre um script numa moldura invisível. st.components.v1.html está a ser retirado do Streamlit: usa-se st.iframe quando existe."""
    if hasattr(st, "iframe"):
        try:
            st.iframe(codigo_html, height=1)
            return
        except Exception:
            pass
    components.html(codigo_html, height=0)


LOGO = Path(__file__).resolve().with_name("logo.png")


@st.cache_resource
def logo_html() -> str:
    """Imagem ao lado do título, incorporada no HTML (não depende de ligações externas). Sem o ficheiro, usa o emoji."""
    try:
        dados = base64.b64encode(LOGO.read_bytes()).decode("ascii")
        return f'<img class="hub-logo" src="data:image/png;base64,{dados}" alt="">'
    except OSError:
        return "📡 "


def esc(texto: object) -> str:
    """Escapa HTML e o símbolo $ (que o Markdown pode tratar como fórmula)."""
    return html.escape(str(texto or ""), quote=True).replace("$", "&#36;")


def para_hora_local(iso: Optional[str]) -> Optional[datetime]:
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(FUSO_LISBOA)


def tempo_relativo(dt: datetime) -> str:
    segundos = int((datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds())
    if segundos < 0:
        return ""
    if segundos < 3600:
        return f"há {max(segundos // 60, 1)} min"
    if segundos < 86400:
        return f"há {segundos // 3600} h"
    dias = segundos // 86400
    if dias < 30:
        return "há 1 dia" if dias == 1 else f"há {dias} dias"
    return ""


def resumir(texto: str, titulo: str, limite: int = 320) -> str:
    """Limpa restos de feeds WordPress e corta o resumo numa palavra inteira."""
    texto = re.sub(r"\s*(O post|The post|O artigo)\s.+?(apareceu primeiro em|appeared first on)\s.+$", "", texto or "", flags=re.I)
    texto = re.sub(r"\s*\[(…|\.\.\.)\]\s*", " ", texto).strip()
    if not texto or texto.strip().lower() == titulo.strip().lower():
        return ""
    if len(texto) <= limite:
        return texto
    return texto[:limite].rsplit(" ", 1)[0].rstrip(" ,.;:-") + "…"


def ligacao_segura(url: str) -> Optional[str]:
    partes = urlsplit(url or "")
    return url if partes.scheme in ("http", "https") and partes.netloc else None


TIPOS_CONTEUDO = {
    "resumo": ("Resumo do feed da fonte", "Texto fornecido pela própria fonte no seu feed. Para ler o artigo completo, abra a notícia original."),
    "excerto": ("Excerto autorizado", "Excerto apresentado ao abrigo de autorização ou licença da fonte. O artigo completo está na notícia original."),
    "integral": ("Artigo autorizado", "Artigo apresentado ao abrigo de autorização ou licença da fonte."),
}


def previsualizacao(noticia: dict, link: str, data: str, id_caixa: str) -> str:
    """Caixa de leitura rápida. Todo o texto vem da base de dados e é escapado; nunca se executa HTML da fonte."""
    tipo = noticia.get("conteudo_tipo") or "resumo"
    if tipo not in TIPOS_CONTEUDO:
        tipo = "resumo"
    if tipo == "resumo":
        # O resumo do feed já está no cartão: repeti-lo na caixa não acrescenta nada. A caixa só aparece
        # quando a fonte autorizou texto adicional (excerto ou integral).
        return ""
    rotulo, nota = TIPOS_CONTEUDO[tipo]
    texto = noticia.get("conteudo") or ""
    paragrafos = [p.strip() for p in re.split(r"\n{2,}", texto) if p.strip()]
    if not paragrafos:
        return ""  # sem texto da fonte não há pré-visualização: o título fica apenas como ligação
    corpo = '<div class="pv-corpo">' + "".join(f"<p>{esc(p)}</p>" for p in paragrafos) + "</div>"
    autor = (noticia.get("autor") or "").strip()
    cabecalho = (
        f'<span class="pv-tipo {tipo}">{esc(rotulo)}</span><strong>{esc(noticia["fonte"])}</strong>'
        + (f"<span>{esc(autor)}</span>" if autor else "")
        + f"<span>{esc(data)}</span>"
    )
    return (
        f'<div class="pv-caixa" id="{id_caixa}" role="region" aria-label="Pré-visualização: {esc(noticia["titulo"])}">'
        f'<div class="pv-cab">{cabecalho}</div>{corpo}'
        f'<div class="pv-rodape"><span class="pv-nota">{esc(nota)}</span>'
        f'<a class="pv-ler" href="{esc(link)}" target="_blank" rel="noopener noreferrer">Ler notícia original</a></div></div>'
    )


def cartao(noticia: dict) -> str:
    """HTML de um cartão. O título é o publicado pela fonte; bloqueadas nunca chegam aqui."""
    link = ligacao_segura(noticia["link"])
    if noticia.get("acesso") == "bloqueado" or not link:
        return ""
    titulo = esc(noticia["titulo"])
    topicos = [t for t in (noticia.get("topicos") or "").split("|") if t] or [noticia.get("categoria") or "Outras"]
    principal = noticia.get("categoria") or topicos[0]
    secundarios = [t for t in topicos if t != principal][:2]

    matiz = MATIZ_CATEGORIA.get(principal, 200)
    etiquetas = f'<span class="badge" style="--h:{matiz}">{esc(principal)}</span>'
    etiquetas += "".join(f'<span class="chip">{esc(t)}</span>' for t in secundarios)
    if noticia.get("acesso") == "nao_verificado":
        etiquetas += '<span class="chip" title="Não foi possível confirmar se o artigo é de acesso livre">acesso por confirmar</span>'

    publicada = para_hora_local(noticia.get("data_publicacao"))
    if publicada:
        relativo = tempo_relativo(publicada)
        data = f"{publicada:%d/%m/%Y %H:%M}" + (f" ({relativo})" if relativo else "")
    else:
        recolhida = para_hora_local(noticia.get("criado_em"))
        data = f"Recolhida em {recolhida:%d/%m/%Y %H:%M}" if recolhida else "Data não indicada"

    id_caixa = f"pv{noticia.get('id', abs(hash(link)) % 10**9)}"
    caixa = previsualizacao(noticia, link, data, id_caixa)
    if caixa:
        titulo_html = (f'<span class="pv"><a href="{esc(link)}" target="_blank" rel="noopener noreferrer" '
                       f'aria-describedby="{id_caixa}">{titulo}</a>'
                       f'<button type="button" class="pv-btn" aria-expanded="false" aria-controls="{id_caixa}" '
                       f'aria-label="Pré-visualizar notícia" title="Pré-visualizar">▾</button>{caixa}</span>')
    else:
        titulo_html = f'<a href="{esc(link)}" target="_blank" rel="noopener noreferrer">{titulo}</a>'
    resumo = resumir(noticia.get("resumo", ""), noticia["titulo"])
    corpo_resumo = f'<p class="nc-resumo">{esc(resumo)}</p>' if resumo else ""

    # Sem imagem (ou se a imagem não carregar) fica visível o nome da fonte sobre a cor da categoria.
    imagem = ligacao_segura(noticia.get("imagem") or "")
    foto = f'<img src="{esc(imagem)}" alt="" referrerpolicy="no-referrer">' if imagem else ""
    return (
        f'<div class="nc"><div class="nc-texto"><div class="nc-topo">{etiquetas}</div>'
        f'<div class="nc-titulo">{titulo_html}'
        '<span class="copiar" role="button" tabindex="0" title="Copiar ligação" aria-label="Copiar ligação"></span></div>'
        f"{corpo_resumo}"
        f'<div class="nc-meta"><strong>{esc(noticia["fonte"])}</strong>{esc(data)}</div></div>'
        f'<a class="nc-img" style="--h:{matiz}" href="{esc(link)}" target="_blank" rel="noopener noreferrer" tabindex="-1">'
        f'{esc(noticia["fonte"])}{foto}</a></div>'
    )


def paginas_visiveis(atual: int, total: int) -> list[Optional[int]]:
    """Números de página a mostrar; None marca reticências (ex.: 1 … 4 5 6 … 12)."""
    if total <= 7:
        return list(range(1, total + 1))
    numeros = {1, total, atual - 1, atual, atual + 1}
    if atual <= 4:
        numeros |= {2, 3, 4, 5}
    if atual >= total - 3:
        numeros |= {total - 4, total - 3, total - 2, total - 1}
    resultado: list[Optional[int]] = []
    anterior = 0
    for n in sorted(x for x in numeros if 1 <= x <= total):
        if n - anterior > 1:
            resultado.append(None)
        resultado.append(n)
        anterior = n
    return resultado


def ir_para_pagina(numero: int) -> None:
    st.session_state["pagina"] = numero
    st.session_state["subir_ao_topo"] = True


def desenhar_paginacao(atual: int, total: int) -> None:
    """Botões numerados no fundo da página."""
    if total <= 1:
        return
    try:
        barra = st.container(horizontal=True, horizontal_alignment="center", gap="small")
    except TypeError:  # versões do Streamlit anteriores a 1.50
        barra = st.container()
    with barra:
        st.button("‹ Anterior", key="pag_anterior", disabled=atual <= 1, on_click=ir_para_pagina, args=(atual - 1,))
        for indice, numero in enumerate(paginas_visiveis(atual, total)):
            if numero is None:
                st.button("…", key=f"pag_ret_{indice}", disabled=True)
            else:
                st.button(
                    str(numero), key=f"pag_{numero}", on_click=ir_para_pagina, args=(numero,),
                    type="primary" if numero == atual else "secondary",
                )
        st.button("Seguinte ›", key="pag_seguinte", disabled=atual >= total, on_click=ir_para_pagina, args=(atual + 1,))


# ---------------------------------------------------------------------------
# Base de dados e atualização automática
# ---------------------------------------------------------------------------


@st.cache_resource
def preparar_base_dados() -> bool:
    criar_base_dados(DB_PATH)
    return True


@st.cache_resource(ttl=3600, show_spinner=False)
def preencher_imagens_em_segundo_plano() -> bool:
    """Notícias sem imagem (guardadas antes de a recolha existir, ou depois de a base ser reposta) ganham-na sem esperar
    pela próxima atualização. Corre fora do pedido da página: as imagens aparecem quando a página for recarregada."""
    def tarefa() -> None:
        try:
            preencher_imagens_pendentes(DB_PATH)
        except Exception:
            pass

    threading.Thread(target=tarefa, daemon=True).start()
    return True


def base_desatualizada() -> Optional[str]:
    """Devolve a hora da recolha prevista que falta fazer (ou None se a base está em dia)."""
    previsto = ultimo_horario_recolha()
    if datetime.now(timezone.utc) < previsto.astimezone(timezone.utc) + MARGEM_RECOLHA_GITHUB:
        previsto = ultimo_horario_recolha(previsto - timedelta(minutes=1))
    ultima = para_hora_local(obter_meta("ultima_actualizacao", DB_PATH))
    if ultima is None or ultima < previsto:
        return previsto.isoformat()
    return None


@st.cache_resource(
    ttl=24 * 3600,
    show_spinner="A recolher as notícias mais recentes das fontes. A primeira carga pode demorar cerca de um minuto.",
)
def atualizacao_automatica(horario: str) -> dict:
    """Corre no máximo uma vez por horário de recolha e por servidor, mesmo com vários utilizadores."""
    try:
        return actualizar_base_dados(DB_PATH)
    except Exception as exc:  # a aplicação nunca deve falhar por causa da recolha
        return {"erro": str(exc)}


@st.cache_data(ttl=600, show_spinner=False)
def procurar_noticias(texto: str, categorias: tuple, periodo: str, datas: tuple, ordem: str, versao: str) -> list[dict]:
    """Todas as notícias que correspondem aos filtros. versao muda a cada atualização e renova a cache."""
    intervalo = OPCOES_PERIODO[periodo]
    desde = ate = None
    if intervalo == "intervalo":
        desde, ate = limites_do_intervalo(datas)
    elif intervalo:
        desde = datetime.now(timezone.utc) - intervalo
    return listar_noticias(
        DB_PATH,
        limite=100_000,
        keyword=texto,
        categorias=list(categorias) or None,
        desde=desde,
        ate=ate,
        ordem=OPCOES_ORDEM[ordem],
    )


def limites_do_intervalo(datas: tuple) -> tuple[Optional[datetime], Optional[datetime]]:
    """Converte (dia inicial, dia final) em instantes UTC, contando dias completos na hora de Lisboa."""
    if not datas:
        return None, None
    inicio, fim = datas[0], datas[-1]
    if inicio > fim:
        inicio, fim = fim, inicio
    desde = datetime.combine(inicio, time.min, tzinfo=FUSO_LISBOA)
    ate = datetime.combine(fim + timedelta(days=1), time.min, tzinfo=FUSO_LISBOA)
    return desde, ate


CALENDARIO_CSS = """
.cal { font-family: "Source Sans Pro", sans-serif; font-size: .82rem; color: var(--st-text-color, #31333F); user-select: none;
       border: 1px solid rgba(128,128,128,.28); border-radius: 10px; padding: .55rem .5rem .45rem; margin-top: -.35rem; }
.cal-cab { display: flex; align-items: center; justify-content: space-between; font-weight: 600; margin-bottom: .35rem; }
.cal-cab span { text-transform: capitalize; }
.cal-cab button { border: 0; background: none; color: inherit; font-size: 1.05rem; width: 1.8rem; height: 1.8rem; border-radius: 6px; cursor: pointer; }
.cal-cab button:hover:not(:disabled) { background: rgba(128,128,128,.16); }
.cal-cab button:disabled { opacity: .3; cursor: default; }
.cal-grelha { display: grid; grid-template-columns: repeat(7, 1fr); row-gap: 2px; text-align: center; }
.cal-sem { font-size: .72rem; opacity: .6; padding: .15rem 0; }
.cal-dia { border: 0; background: none; color: inherit; font: inherit; padding: .32rem 0; cursor: pointer; border-radius: 0; }
@media (hover: hover) { .cal-dia:hover:not(:disabled) { outline: 1px solid #0E7C9B; outline-offset: -1px; border-radius: 6px; } }
.cal-dia:focus-visible { outline: 2px solid #0E7C9B; outline-offset: -2px; border-radius: 6px; }
.cal-dia.fora { opacity: .35; }
.cal-dia:disabled { opacity: .25; cursor: default; }
.cal-dia.meio { background: rgba(14,124,155,.14); }
.cal-dia.ini, .cal-dia.fim { background: #0E7C9B; color: #fff; font-weight: 600; }
.cal-dia.ini { border-radius: 6px 0 0 6px; } .cal-dia.fim { border-radius: 0 6px 6px 0; } .cal-dia.ini.fim { border-radius: 6px; }
.cal-dia.hoje:not(.ini):not(.fim) { font-weight: 700; text-decoration: underline; text-underline-offset: 3px; }
.cal-nota { font-size: .72rem; opacity: .7; margin-top: .35rem; text-align: center; }
"""

# Corre no navegador: desenha o mês, navega entre meses e devolve o intervalo escolhido (dois cliques).
CALENDARIO_JS = """
export default function (componente) {
  const { data, parentElement, setTriggerValue } = componente;
  const MESES = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
  const SEMANA = ['S','T','Q','Q','S','S','D'];
  const iso = (d) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const ler = (t) => { const [a, m, d] = t.split('-').map(Number); return new Date(a, m - 1, d); };
  let raiz = parentElement.querySelector('.cal');
  if (!raiz) { raiz = document.createElement('div'); raiz.className = 'cal'; parentElement.appendChild(raiz); }
  const hoje = ler(data.hoje);
  const ini = data.inicio ? ler(data.inicio) : null;
  const fim = data.fim ? ler(data.fim) : null;
  // O mês visível e o primeiro clique ficam guardados no elemento, para sobreviverem aos redesenhos.
  const chave = (data.inicio || '') + '|' + (data.fim || '');
  if (raiz._chave !== chave) {
    raiz._chave = chave; raiz._pendente = null;
    const base = fim || ini || hoje;
    raiz._mes = new Date(base.getFullYear(), base.getMonth(), 1);
  }
  const desenhar = () => {
    const mes = raiz._mes, pend = raiz._pendente;
    const a = pend || ini, b = pend ? null : fim;
    const primeiro = new Date(mes.getFullYear(), mes.getMonth(), 1);
    const inicioGrelha = new Date(primeiro); inicioGrelha.setDate(1 - ((primeiro.getDay() + 6) % 7));
    const ultimoMes = mes.getFullYear() === hoje.getFullYear() && mes.getMonth() === hoje.getMonth();
    let h = '<div class="cal-cab"><button type="button" data-nav="-1" aria-label="Mês anterior">‹</button>'
          + '<span>' + MESES[mes.getMonth()] + ' ' + mes.getFullYear() + '</span>'
          + '<button type="button" data-nav="1" aria-label="Mês seguinte"' + (ultimoMes ? ' disabled' : '') + '>›</button></div>'
          + '<div class="cal-grelha">' + SEMANA.map((x) => '<div class="cal-sem">' + x + '</div>').join('');
    for (let i = 0; i < 42; i++) {
      const d = new Date(inicioGrelha); d.setDate(inicioGrelha.getDate() + i);
      if (i === 35 && d.getMonth() !== mes.getMonth()) break;
      const c = ['cal-dia'];
      if (d.getMonth() !== mes.getMonth()) c.push('fora');
      if (iso(d) === data.hoje) c.push('hoje');
      if (a && iso(d) === iso(a)) c.push('ini');
      if ((b && iso(d) === iso(b)) || (a && !b && iso(d) === iso(a))) c.push('fim');
      if (a && b && d > a && d < b) c.push('meio');
      h += '<button type="button" class="' + c.join(' ') + '" data-dia="' + iso(d) + '"' + (d > hoje ? ' disabled' : '') + '>' + d.getDate() + '</button>';
    }
    h += '</div><div class="cal-nota">' + (pend ? 'Escolha agora o último dia.' : 'Escolha o primeiro e o último dia.') + '</div>';
    raiz.innerHTML = h;
  };
  raiz.onclick = (e) => {
    const nav = e.target.closest('[data-nav]');
    if (nav && !nav.disabled) {
      raiz._mes = new Date(raiz._mes.getFullYear(), raiz._mes.getMonth() + Number(nav.dataset.nav), 1);
      desenhar(); return;
    }
    const dia = e.target.closest('[data-dia]');
    if (!dia || dia.disabled) return;
    const d = ler(dia.dataset.dia);
    if (!raiz._pendente) { raiz._pendente = d; desenhar(); return; }
    const p = raiz._pendente; raiz._pendente = null;
    const [x, y] = p <= d ? [p, d] : [d, p];
    setTriggerValue('intervalo', [iso(x), iso(y)]);
    desenhar();
  };
  desenhar();
}
"""

try:
    from streamlit.components.v2 import component as _componente_v2

    _calendario = _componente_v2("hub_calendario", css=CALENDARIO_CSS, js=CALENDARIO_JS)
except Exception:  # versões do Streamlit sem componentes v2: fica só a escolha por campos
    _calendario = None


def _intervalo_do_calendario() -> None:
    """Passa o intervalo clicado no calendário para os campos de data (antes de estes serem desenhados)."""
    valor = st.session_state.get("cal_datas")
    intervalo = getattr(valor, "intervalo", None) if valor is not None else None
    if intervalo is None and isinstance(valor, dict):
        intervalo = valor.get("intervalo")
    if intervalo and len(intervalo) == 2:
        st.session_state["f_datas"] = tuple(datetime.strptime(t, "%Y-%m-%d").date() for t in intervalo)
        st.session_state["f_periodo"] = PERIODO_INTERVALO


def _datas_escritas() -> None:
    """Datas escritas nos campos: o período passa a «Intervalo de datas»."""
    st.session_state["f_periodo"] = PERIODO_INTERVALO


@st.cache_data(ttl=600, show_spinner=False)
def primeira_data(versao: str):
    """Dia da notícia mais antiga visível (para mostrar «Todo o período» no calendário)."""
    try:
        antiga = listar_noticias(DB_PATH, limite=1, ordem="antigas")
        dt = para_hora_local(antiga[0]["data_ordem"]) if antiga else None
        return dt.date() if dt else None
    except Exception:
        return None


def datas_do_periodo(periodo: str) -> tuple:
    """Intervalo de dias que corresponde a uma opção da gaveta «Período»."""
    hoje = datetime.now(FUSO_LISBOA).date()
    intervalo = OPCOES_PERIODO.get(periodo)
    if intervalo is None:
        inicio = primeira_data(str(obter_meta("ultima_actualizacao", DB_PATH))) or hoje - timedelta(days=30)
        return (min(inicio, hoje), hoje)
    if isinstance(intervalo, timedelta):
        return ((datetime.now(FUSO_LISBOA) - intervalo).date(), hoje)
    return st.session_state.get("f_datas") or (hoje - timedelta(days=7), hoje)


def _periodo_mudou() -> None:
    """Escolha na gaveta: o calendário passa a mostrar o intervalo correspondente."""
    periodo = st.session_state.get("f_periodo")
    if periodo and periodo != PERIODO_INTERVALO:
        st.session_state["f_datas"] = datas_do_periodo(periodo)


def desenhar_calendario() -> tuple:
    """Campos «de» e «até» e, logo abaixo, o calendário sempre aberto. Devolve as datas escolhidas."""
    hoje = datetime.now(FUSO_LISBOA).date()
    if "f_datas" not in st.session_state:
        st.session_state["f_datas"] = datas_do_periodo(st.session_state.get("f_periodo", "Todo o período"))
    escolha = st.date_input(
        "Entre as datas",
        key="f_datas",
        format="DD/MM/YYYY",
        max_value=hoje,
        on_change=_datas_escritas,
        help="Clique no calendário no primeiro e no último dia do intervalo, ou escreva as datas nos campos.",
    )
    datas = tuple(escolha) if isinstance(escolha, (tuple, list)) else (escolha,)
    if _calendario is not None:
        _calendario(
            key="cal_datas",
            data={
                "hoje": hoje.isoformat(),
                "inicio": datas[0].isoformat() if datas else None,
                "fim": datas[-1].isoformat() if datas else None,
            },
            on_intervalo_change=_intervalo_do_calendario,
        )
    if len(datas) == 1:
        st.caption("Escolha a data final.")
    return datas


# ---------------------------------------------------------------------------
# Filtro de categorias (topo da página)
# ---------------------------------------------------------------------------


def desenhar_filtro_categorias() -> tuple:
    """Todas as categorias como etiquetas selecionáveis (uma ou várias). Devolve as escolhidas."""
    existentes = [c["categoria"] for c in listar_categorias(DB_PATH)]
    opcoes = list(dict.fromkeys(ORDEM_FILTRO_TOPO + list(ORDEM_CATEGORIAS) + existentes))
    # Se uma categoria deixar de existir, a escolha anterior é descartada.
    st.session_state["f_categorias"] = [c for c in (st.session_state.get("f_categorias") or []) if c in opcoes]
    escolhidas = st.pills("Categorias", opcoes, selection_mode="multi", key="f_categorias", label_visibility="collapsed")
    return tuple(escolhidas or ())


def pedir_atualizacao() -> None:
    st.session_state["pedir_atualizacao"] = True


def atualizar_agora() -> None:
    with st.spinner("A recolher notícias e a verificar o acesso a cada artigo. Pode demorar cerca de um minuto."):
        try:
            st.session_state["resultado_atualizacao"] = ("ok", actualizar_base_dados(DB_PATH))
        except Exception as exc:
            st.session_state["resultado_atualizacao"] = ("erro", str(exc))
    st.session_state["pagina"] = 1


def texto_atualizado(ultima: datetime) -> str:
    """Ex.: «Atualizado há 8 h (07:25)»; noutro dia: «Atualizado há 2 dias (28/11, 07:25)»."""
    hora = f"{ultima:%H:%M}" if ultima.date() == datetime.now(FUSO_LISBOA).date() else f"{ultima:%d/%m}, {ultima:%H:%M}"
    relativo = tempo_relativo(ultima)
    return f"Atualizado {relativo} ({hora})" if relativo else f"Atualizado a {ultima:%d/%m/%Y} ({ultima:%H:%M})"


def desenhar_cabecalho() -> None:
    """Logótipo e título à esquerda, pesquisa ao centro, estado e botão «Atualizar» à direita."""
    with st.container(key="hub_cab", horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(f'<h1 class="hub-titulo">{logo_html()}<span>Hub de Inovação</span></h1>', unsafe_allow_html=True,
                    width="content")
        st.text_input("Pesquisar", key="f_pesquisa", placeholder="🔎 Pesquisar notícias (ex.: 5G, operador, satélite)",
                      label_visibility="collapsed", width="stretch")
        ultima = para_hora_local(obter_meta("ultima_actualizacao", DB_PATH))
        if ultima:
            texto = texto_atualizado(ultima)
            estado = f'<div class="hub-estado" title="Última atualização: {ultima:%d/%m/%Y às %H:%M}">{texto}</div>'
        else:
            estado = '<div class="hub-estado">Ainda sem atualização</div>'
        with st.container(key="hub_cab_dir", horizontal=True, horizontal_alignment="right", vertical_alignment="center",
                          gap="small", width="content"):
            st.markdown(estado, unsafe_allow_html=True, width="content")
            st.button("Atualizar", type="primary", key="btn_atualizar", help="Recolher agora as notícias das fontes",
                      on_click=pedir_atualizacao)


# ---------------------------------------------------------------------------
# Barra lateral
# ---------------------------------------------------------------------------


def desenhar_barra_lateral() -> dict:
    with st.sidebar:
        contagens = {item["fonte"]: item["total"] for item in contar_por_fonte(DB_PATH)}
        total = sum(contagens.values())
        nomes = [f["nome"] for f in FONTES] + [n for n in contagens if n not in {f["nome"] for f in FONTES}]

        st.markdown("### Filtros")
        periodo = st.selectbox("Período", list(OPCOES_PERIODO), key="f_periodo", on_change=_periodo_mudou)
        datas_escolhidas = desenhar_calendario()
        periodo = st.session_state.get("f_periodo", periodo)
        datas = datas_escolhidas if OPCOES_PERIODO[periodo] == "intervalo" else ()
        ordem = st.selectbox("Ordenar por", list(OPCOES_ORDEM), key="f_ordem")

        st.metric("Notícias recolhidas", total)
        with st.expander("Estatísticas por fonte"):
            maximo = max(contagens.values(), default=1) or 1
            barras = "".join(
                f'<div class="est-linha"><span>{esc(n)}</span><span>{contagens.get(n, 0)}</span></div>'
                f'<div class="est-barra"><i style="width:{round(100 * contagens.get(n, 0) / maximo)}%"></i></div>'
                for n in nomes
            )
            st.markdown(barras + '<div class="est-final"></div>', unsafe_allow_html=True)

        with st.expander("Estado das fontes"):
            resumo = obter_meta("ultimo_resumo", DB_PATH) or {}
            fontes = resumo.get("fontes", {})
            if not fontes:
                st.caption("Sem dados da última atualização.")
            for nome, dados in fontes.items():
                bom = str(dados.get("estado", "")).startswith("ok")
                aviso = f"<small>{esc(dados['avisos'][0])}</small>" if dados.get("avisos") and not bom else ""
                st.markdown(
                    f'<div class="fonte-linha"><span class="dot {"ok" if bom else "falha"}"></span>'
                    f'<strong>{esc(nome)}</strong>: {esc(dados.get("estado", ""))}, '
                    f'{dados.get("filtrados", 0)} aceites em {dados.get("recolhidos", 0)}{aviso}</div>',
                    unsafe_allow_html=True,
                )
            if resumo.get("total_bloqueadas"):
                st.caption(f"Na última atualização, {resumo['total_bloqueadas']} notícias de acesso reservado foram ocultadas.")

    return {
        "texto": st.session_state.get("f_pesquisa", ""),
        "periodo": periodo,
        "datas": datas,
        "ordem": ordem,
        "total_base": total,
    }


# ---------------------------------------------------------------------------
# Página principal
# ---------------------------------------------------------------------------


def main() -> None:
    st.markdown(ESTILO, unsafe_allow_html=True)
    preparar_base_dados()
    preencher_imagens_em_segundo_plano()

    if st.session_state.pop("subir_ao_topo", False):
        # Depois de mudar de página, volta ao início da lista.
        executar_script(
            "<script>const t = window.parent.document.querySelector('.hub-titulo');"
            "if (t) t.scrollIntoView({block: 'start'});</script>"
        )
    desenhar_cabecalho()
    if st.session_state.pop("pedir_atualizacao", False):
        # O aviso de espera aparece por baixo do cabeçalho, para não desarrumar o título, a pesquisa e o botão.
        with st.container(key="hub_aviso"):
            atualizar_agora()
        st.rerun()
    filtros = desenhar_barra_lateral()
    categorias = desenhar_filtro_categorias()

    resultado = st.session_state.pop("resultado_atualizacao", None)
    if resultado:
        tipo, dados = resultado
        if tipo == "erro":
            st.error(f"A atualização falhou: {dados}")
        elif dados.get("total_recolhidos", 0) == 0:
            st.error("Não foi possível obter notícias de nenhuma fonte. Verifique a ligação à Internet e o painel «Estado das fontes» na barra lateral.")

    if filtros["total_base"] == 0:
        st.info("A base de dados está vazia. Clique em «Atualizar» no topo da página para recolher as notícias das fontes.")
        return

    # Novos filtros voltam sempre à primeira página.
    assinatura = (filtros["texto"], categorias, filtros["periodo"], filtros["datas"], filtros["ordem"])
    if st.session_state.get("assinatura") != assinatura:
        st.session_state["assinatura"] = assinatura
        st.session_state["pagina"] = 1

    try:
        noticias = procurar_noticias(*assinatura, versao=str(obter_meta("ultima_actualizacao", DB_PATH)))
    except Exception as exc:
        st.error(f"Não foi possível ler a base de dados: {exc}")
        return

    if not noticias:
        st.warning("Nenhuma notícia corresponde aos filtros selecionados. Experimente alargar o período ou desativar categorias.")
        return

    total_paginas = -(-len(noticias) // NOTICIAS_POR_PAGINA)
    pagina = min(max(int(st.session_state.get("pagina", 1)), 1), total_paginas)
    st.session_state["pagina"] = pagina
    inicio = (pagina - 1) * NOTICIAS_POR_PAGINA
    mostrar = noticias[inicio:inicio + NOTICIAS_POR_PAGINA]

    st.markdown(
        f'<div class="hub-info">A mostrar {inicio + 1}–{inicio + len(mostrar)} de {len(noticias)} notícias</div>',
        unsafe_allow_html=True,
    )
    st.markdown("".join(cartao(n) for n in mostrar), unsafe_allow_html=True)

    if total_paginas > 1:
        st.markdown(f'<div class="pag-info">Página {pagina} de {total_paginas}</div>', unsafe_allow_html=True)
    desenhar_paginacao(pagina, total_paginas)

    nomes_fontes = ", ".join(f["nome"] for f in FONTES)
    st.markdown(
        '<div class="rodape-nota">'
        f"Fontes monitorizadas: {nomes_fontes}. Só são apresentadas notícias de acesso livre. "
        "Os títulos e as ligações são os publicados pelas fontes. "
        "Ferramenta de acompanhamento informativo, sem carácter oficial."
        "</div>"
        '<div class="rodape-autor">Autor: FVC · dez. 2026</div>',
        unsafe_allow_html=True,
    )
    executar_script(SCRIPT_COPIAR)


main()
