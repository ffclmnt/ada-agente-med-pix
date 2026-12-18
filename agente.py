"""Motor do agente: loop, confirmação, consumo e trace. É igual nas três ideias.
O que muda de um agente para outro está em dominio.py.

Rodar:   python agente.py "sua pergunta"
Falha:   python agente.py --falha "sua pergunta"   (a consulta comum quebra de propósito)
Chat:    python agente.py --chat                   (conversa contínua; digite sair para encerrar)
"""
import json
import sys
import time
from pathlib import Path

import dominio

MODELO = "claude-haiku-5-5"
TETO_VOLTAS = 8          # bater no teto é falha, não resposta
PASTA = Path(__file__).resolve().parent


def pedir_confirmacao(nome, argumentos):
    print("\n=== AÇÃO SENSÍVEL: preciso da sua decisão ===")
    print("Ferramenta:", nome)
    print("Argumentos:", json.dumps(argumentos, ensure_ascii=False))
    print("Efeito:    ", dominio.efeito(argumentos))
    print("Motivo:    ", argumentos.get("motivo", "(não informado)"))
    return input("Autoriza? Digite 'sim' para confirmar ou 'não' para recusar: ").strip().lower() == "sim"


def executar(nome, argumentos, confirmar, recusadas):
    """Devolve (resultado, decisão humana). Um erro nunca derruba o agente."""
    if nome not in dominio.FUNCOES:
        return {"erro": f"A ferramenta {nome} não existe."}, None
    decisao = None
    try:
        if nome == dominio.SENSIVEL:
            bloqueio = dominio.validar(**argumentos)      # 1º: a regra no código
            if bloqueio:
                return {"erro": "BLOQUEADO PELO CÓDIGO: " + bloqueio}, "bloqueada"
            chave = argumentos.get("numero")
            if chave in recusadas:
                return {"erro": "Uma pessoa já recusou esta ação. Não tente de novo."}, "recusada"
            if not confirmar(nome, argumentos):           # 2º: a pessoa
                recusadas.add(chave)
                return {"erro": "Ação NÃO executada: recusada por uma pessoa. Não tente de novo."}, "recusada"
            decisao = "aprovada"
        return dominio.FUNCOES[nome](**argumentos), decisao
    except Exception as erro:
        return {"erro": f"Falha em {nome}: {erro}"}, decisao


def rodar(cliente, pergunta, confirmar=pedir_confirmacao, teto=TETO_VOLTAS, historico=None):
    historico = [] if historico is None else historico    # no modo chat, a conversa continua entre perguntas
    historico.append({"role": "user", "content": pergunta})
    trace = {"pergunta": pergunta, "voltas": [], "estado": None, "resposta": None}
    recusadas, entrada, saida = set(), 0, 0

    for volta in range(1, teto + 1):
        resposta = cliente.messages.create(model=MODELO, max_tokens=4000, system=dominio.INSTRUCOES,
                                           tools=dominio.CARDAPIO, messages=historico)
        entrada += resposta.usage.input_tokens
        saida += resposta.usage.output_tokens
        historico.append({"role": "assistant", "content": resposta.content})
        passo = {"volta": volta, "tokens_entrada": resposta.usage.input_tokens,
                 "tokens_saida": resposta.usage.output_tokens, "chamadas": []}
        trace["voltas"].append(passo)
        print(f"volta {volta} | consumo: {resposta.usage.input_tokens} entrada, "
              f"{resposta.usage.output_tokens} saída")

        if resposta.stop_reason in ("max_tokens", "refusal"):
            trace["estado"] = f"falha: {resposta.stop_reason}"
            break

        pedidos = [b for b in resposta.content if b.type == "tool_use"]
        if not pedidos:                                   # parada: não pediu ferramenta
            trace["estado"] = "concluído"
            trace["resposta"] = "\n".join(b.text for b in resposta.content if b.type == "text")
            break

        resultados = []
        for pedido in pedidos:
            inicio = time.perf_counter()
            resultado, decisao = executar(pedido.name, pedido.input, confirmar, recusadas)
            texto = json.dumps(resultado, ensure_ascii=False)
            tamanho = cliente.messages.count_tokens(
                model=MODELO, messages=[{"role": "user", "content": texto}]).input_tokens
            passo["chamadas"].append({"ferramenta": pedido.name, "argumentos": pedido.input,
                                      "resultado": resultado, "tamanho_tokens": tamanho,
                                      "segundos": round(time.perf_counter() - inicio, 3),
                                      "decisao_humana": decisao})
            print(f"        {pedido.name} {pedido.input} -> {texto[:110]}")
            resultados.append({"type": "tool_result", "tool_use_id": pedido.id,
                               "content": texto, "is_error": "erro" in resultado})
        historico.append({"role": "user", "content": resultados})
    else:
        trace["estado"] = "falha: teto de voltas"

    trace["total"] = {"voltas": len(trace["voltas"]), "entrada": entrada, "saida": saida}
    return trace


def quebrada(**_):
    raise ConnectionError("sistema de consulta fora do ar (falha simulada)")


def conversar(cliente):
    """Modo chat: você fala, o agente responde, e a conversa continua até você digitar 'sair'."""
    historico, turnos = [], []
    print(
        "\n=== Assistente de triagem de devolução de Pix (MED) ===\n"
        "Você fala como falaria com um atendente. Sempre diga o VALOR do Pix\n"
        "e conte, em poucas palavras, o que aconteceu. Exemplos:\n"
        "  - Fui enganada por uma ligação e fiz um Pix de R$ 1.200. Quero a devolução.\n"
        "  - Digitei a chave errada num Pix de R$ 89,90. Dá para pedir de volta?\n"
        "  - Quanto tempo eu tenho para pedir a devolução de um Pix?\n"
        "  - O MED vale para transferência internacional?\n"
        "Comandos: 'sair' encerra a conversa e salva o trace.\n"
        "Antes de qualquer ação importante, o agente vai pedir a sua confirmação (sim/não)."
    )
    while True:
        pergunta = input("\nVocê: ").strip()
        if pergunta.lower() == "sair":
            break
        if not pergunta:
            continue
        trace = rodar(cliente, pergunta, historico=historico)
        turnos.append(trace)
        print("\nAgente:", trace["resposta"] or f"Não concluí o atendimento ({trace['estado']}).")
        decidiu = any(c["ferramenta"] == dominio.SENSIVEL and c["decisao_humana"]
                      for v in trace["voltas"] for c in v["chamadas"])
        if decidiu:    # a ação sensível foi aprovada, recusada ou bloqueada: o atendimento acabou
            print("\nPosso ajudar com algo mais? Caso contrário, digite 'sair' para encerrar a conversa.")
        else:          # o agente ainda está esperando uma resposta sua
            print("\n(Responda ao agente ou digite 'sair' para encerrar a conversa.)")
    if turnos:
        pasta = PASTA / "traces"
        pasta.mkdir(exist_ok=True)
        arquivo = pasta / f"chat-{time.strftime('%Y%m%d-%H%M%S')}.json"
        arquivo.write_text(json.dumps({"turnos": turnos}, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Trace da conversa salvo em", arquivo)


def main():
    from anthropic import Anthropic
    from dotenv import load_dotenv

    load_dotenv(PASTA / ".env")
    argumentos = sys.argv[1:]
    if "--falha" in argumentos:
        argumentos.remove("--falha")
        dominio.FUNCOES[dominio.CONSULTA] = quebrada
    if "--chat" in argumentos:
        conversar(Anthropic())
        return
    pergunta = " ".join(argumentos) or dominio.PERGUNTA_PADRAO
    trace = rodar(Anthropic(), pergunta)
    print("\n" + (trace["resposta"] or f"Não concluí o atendimento ({trace['estado']})."))
    print("Consumo total:", trace["total"])
    pasta = PASTA / "traces"
    pasta.mkdir(exist_ok=True)
    arquivo = pasta / f"{time.strftime('%Y%m%d-%H%M%S')}.json"
    arquivo.write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Trace salvo em", arquivo)


if __name__ == "__main__":
    main()
