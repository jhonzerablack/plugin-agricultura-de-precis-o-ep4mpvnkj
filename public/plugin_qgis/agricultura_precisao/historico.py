# -*- coding: utf-8 -*-
"""
Histórico local e fila de reenvio do plugin (v1.2.0), em JSON no computador
do usuário (pasta ~/.qgis_agricultura_precisao).

Duas responsabilidades, nenhum acesso à rede:

1. HISTÓRICO — cada cálculo de índices grava um registro (talha, data do
   voo, valores dos 4 índices, raster de origem). É o que alimenta a seção
   "Comparar Voos" da aba Índices de Vegetação.

2. FILA DE REENVIO — se o envio ao Painel Web falhar (firewall/proxy da
   rede corporativa, sem internet etc.), o payload é gravado na fila em
   vez de ser perdido. Ao reabrir a aba (ou clicar em "Reenviar
   Pendentes"), a fila é reenviada um item por vez: só sai da fila o que
   o painel confirmar.
"""

import json
import os
from datetime import datetime

# Pasta base de dados do plugin (a mesma raiz usada pelas execuções de terreno)
PASTA_DADOS = os.path.join(os.path.expanduser("~"), ".qgis_agricultura_precisao")

ARQUIVO_HISTORICO = os.path.join(PASTA_DADOS, "historico_voos.json")
ARQUIVO_FILA = os.path.join(PASTA_DADOS, "fila_envio.json")

# Limites de segurança: histórico cresce para sempre? Não — mantém os 200
# voos mais recentes; a fila mantém no máximo 100 resultados pendentes.
MAX_HISTORICO = 200
MAX_FILA = 100


def _carregar_json(caminho, padrao):
    """Lê um arquivo JSON da pasta de dados; corrompido/ausente = padrão."""
    try:
        with open(caminho, "r", encoding="utf-8") as arq:
            dados = json.load(arq)
            if isinstance(dados, list):
                return dados
    except Exception:
        pass
    return padrao


def _salvar_json(caminho, dados):
    """Grava um arquivo JSON (criando a pasta se preciso). Nunca levanta."""
    try:
        if not os.path.isdir(PASTA_DADOS):
            os.makedirs(PASTA_DADOS, exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as arq:
            json.dump(dados, arq, ensure_ascii=False, indent=1)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Histórico de voos (para a série temporal)
# ---------------------------------------------------------------------------
def registrar_voo(valores, talha, data_voo, raster_nome=""):
    """Grava um cálculo de índices no histórico local.

    `valores` é o dict de valores_calculados (normalizado -1..1).
    Retorna o registro gravado, ou None se a gravação falhar.
    """
    try:
        registro = {
            "talha": str(talha or "Talhão sem nome"),
            "data_voo": str(data_voo),
            "raster": str(raster_nome or ""),
            "vari": float(valores.get("vari", 0.0) or 0.0),
            "exg": float(valores.get("exg", 0.0) or 0.0),
            "gli": float(valores.get("gli", 0.0) or 0.0),
            "tgi": float(valores.get("tgi", 0.0) or 0.0),
            "pixels": int(valores.get("total_pixels_amostrados", 0) or 0),
            "registrado_em": datetime.now().strftime("%d/%m/%Y %H:%M"),
        }
    except Exception:
        return None

    historico = _carregar_json(ARQUIVO_HISTORICO, [])
    historico.append(registro)
    # mantém apenas os MAX_HISTORICO mais recentes
    historico = historico[-MAX_HISTORICO:]
    _salvar_json(ARQUIVO_HISTORICO, historico)
    return registro


def listar_voos():
    """Devolve o histórico (lista de registros, mais recente por último)."""
    return _carregar_json(ARQUIVO_HISTORICO, [])


def rotulo_voo(registro):
    """Rótulo curto de um voo para os combos: data — talha (índice)."""
    return "{} — {}".format(
        registro.get("data_voo", "?"), registro.get("talha", "Talhão sem nome")
    )


def variacao_rotulo(delta):
    """Seta ↑/↓/→ com a direção da variação (positiva = melhora no vigor)."""
    if delta > 0.005:
        return "↑"
    if delta < -0.005:
        return "↓"
    return "→"


# ---------------------------------------------------------------------------
# Fila de reenvio (cache local quando a rede falha)
# ---------------------------------------------------------------------------
def contar_fila():
    """Quantidade de resultados aguardando reenvio."""
    return len(_carregar_json(ARQUIVO_FILA, []))


def enfileirar(payload, motivo=""):
    """Grava um payload na fila de reenvio (cache local de envio).

    Retorna (True, posição na fila) em caso de sucesso.
    """
    fila = _carregar_json(ARQUIVO_FILA, [])
    item = {
        "payload": payload,
        "motivo": str(motivo or "")[:300],
        "enfileirado_em": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "tentativas": 0,
    }
    fila.append(item)
    # nunca cresce sem limite: os mais antigos cedem lugar
    fila = fila[-MAX_FILA:]
    if _salvar_json(ARQUIVO_FILA, fila):
        return True, len(fila)
    return False, len(fila)


def remover_da_fila(indice):
    """Remove o item `indice` da fila (0 = mais antigo). Best-effort."""
    fila = _carregar_json(ARQUIVO_FILA, [])
    if 0 <= indice < len(fila):
        del fila[indice]
        _salvar_json(ARQUIVO_FILA, fila)


def esvaziar_fila():
    """Descarta toda a fila (usada após limpeza manual pelo usuário)."""
    return _salvar_json(ARQUIVO_FILA, [])


def itens_fila():
    """Devolve a fila como lista de dicts (payload, motivo, enfileirado_em)."""
    return _carregar_json(ARQUIVO_FILA, [])
