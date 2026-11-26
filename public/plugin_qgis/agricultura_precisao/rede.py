# -*- coding: utf-8 -*-
"""
Envio HTTP do plugin para o Painel Web, com tolerância a falhas de rede.

Desde a v1.1.4:
- 2 tentativas automáticas antes de falhar (útil para instabilidades momentâneas
  de rede, comuns em redes corporativas);
- timeout maior (30 s), pois proxies/filtros de conteúdo podem demorar a
  responder;
- mensagens de erro em português que explicam as causas prováveis — em especial
  o caso de firewall/proxy corporativo interceptando HTTPS (o erro clássico é
  "SSL: UNEXPECTED_EOF_WHILE_READING" em redes com filtro de conteúdo, como as
  de órgãos públicos), em vez de mostrar o traceback SSL cru;
- a verificação do certificado SSL NUNCA é desativada: se a rede corporativa
  exigir inspeção de TLS, o certificado da rede deve ser instalado no Windows
  (o Python do QGIS usa o repositório de certificados do OpenSSL).
"""

import json
import socket
import ssl
import urllib.error
import urllib.request

TIMEOUT_SEGUNDOS = 30
NUM_TENTATIVAS = 2

USER_AGENT_BASE = "QGIS-Plugin-AgriculturaPrecisao"


def _descricao_erro_rede(ex):
    """Traduz exceções urllib/ssl/http.client para mensagens amigáveis."""
    texto = str(ex) or ex.__class__.__name__
    tipo = ex.__class__.__name__

    erros_ssl = (
        "SSL",
        "CERTIFICATE",
        "certificate",
        "EOF occurred in violation",
        "UNEXPECTED_EOF",
        "WRONG_VERSION_NUMBER",
        "handshake",
    )
    if isinstance(ex, ssl.SSLError) or any(s in texto for s in erros_ssl):
        return (
            "Falha segura na conexão (SSL/TLS).\n\n"
            "Isso normalmente NÃO é um problema do plugin nem do Painel Web: "
            "a rede em uso (ex.: rede corporativa da Emater, computador do "
            "Estado) costuma ter firewall ou proxy que intercepta conexões "
            "HTTPS e interrompe a comunicação.\n\n"
            "O que fazer:\n"
            "1. Tente novamente — às vezes funciona na segunda tentativa.\n"
            "2. Se possível, teste em outra rede (ex.: hotspot do celular).\n"
            "3. Peça ao TI da sua instituição para liberar o acesso HTTPS ao "
            "endereço do Painel Web (o domínio termina em goskip.dev) ou para "
            "instalar o certificado de segurança da rede neste computador."
        ), True
    if isinstance(ex, urllib.error.URLError) and isinstance(getattr(ex, "reason", None), socket.timeout):
        texto = "Tempo de resposta esgotado (timeout)"
    if "timed out" in texto or "Tempo de resposta esgotado" in texto or isinstance(ex, socket.timeout):
        return (
            "A conexão demorou demais e o tempo limite foi atingido ({} s).\n\n"
            "Causas prováveis: internet lenta ou instável, ou firewall/proxy da "
            "rede (ex.: rede corporativa da Emater) atrasando ou bloqueando o "
            "acesso.\n\n"
            "O que fazer:\n"
            "1. Tente novamente.\n"
            "2. Se persistir, teste em outra rede ou fale com o TI da sua "
            "instituição para liberar o endereço do Painel Web."
        ), True
    if isinstance(ex, urllib.error.URLError):
        motivo = getattr(ex, "reason", texto)
        return (
            "Não foi possível alcançar o servidor do Painel Web.\n\n"
            "Detalhe técnico: {}\n\n"
            "Causas prováveis: sem internet no momento, endereço (URL) errado, "
            "ou firewall/proxy da rede bloqueando o acesso.\n\n"
            "O que fazer:\n"
            "1. Verifique se outros sites abrem normalmente neste computador.\n"
            "2. Confira a URL do Painel Web no campo acima.\n"
            "3. Tente novamente; se persistir, fale com o TI da sua instituição."
        ).format(motivo), True
    return texto, False


def enviar_json(endpoint, payload, versao_plugin, timeout=TIMEOUT_SEGUNDOS, tentativas=NUM_TENTATIVAS):
    """Envia um POST JSON ao endpoint, com retries e erros traduzidos.

    Retorna (dicionario_resposta, None) em caso de sucesso ou
    (None, mensagem_de_erro_amigavel) em caso de falha.

    A mensagem de erro de HTTP (4xx/5xx) vem como exceção urllib.error.HTTPError
    para o chamador tratar — ela é levantada de novo.
    """
    dados = json.dumps(payload).encode("utf-8")
    ultima_excecao = None

    for _ in range(max(1, int(tentativas))):
        req = urllib.request.Request(
            endpoint,
            data=dados,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "{}/{}".format(USER_AGENT_BASE, versao_plugin),
            },
            method="POST",
        )
        try:
            # urllib usa automaticamente proxies do sistema (variáveis
            # HTTP_PROXY/HTTPS_PROXY ou configuração do Windows) via getproxies().
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                corpo = resp.read().decode("utf-8")
                return json.loads(corpo), None
        except urllib.error.HTTPError:
            raise  # erro do servidor (4xx/5xx): o chamador mostra a resposta
        except (urllib.error.URLError, ssl.SSLError, socket.timeout, OSError, ValueError) as ex:
            ultima_excecao = ex

    mensagem, _ = _descricao_erro_rede(ultima_excecao)
    return None, mensagem
