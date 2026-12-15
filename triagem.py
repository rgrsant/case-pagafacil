"""Lê tickets.json, mascara dados de cartão ANTES da IA e gera fila.html por prioridade."""
import html
import json
import re

# 13 a 19 dígitos com espaço/hífen opcional. Mascara SEMPRE (sem checar Luhn):
# melhor esconder um protocolo por engano do que vazar um cartão digitado errado.
PADRAO_CARTAO = re.compile(r"(?<!\d)\d(?:[ .-]?\d){12,18}(?!\d)")
PADRAO_CVV = re.compile(r"\b(CVV|CVC|c[óo]digo de seguran[çc]a)(\s*:?\s*)\d{3,4}\b", re.IGNORECASE)
PADRAO_VALIDADE = re.compile(r"\b(validade|venc\.?|expira)(\s*:?\s*)\d{2}/\d{2,4}\b", re.IGNORECASE)


def mascarar_cartao(texto: str) -> str:
    """Esconde cartão (mantém 4 últimos), CVV e validade."""
    def substituir(m):
        trecho = m.group(0)
        restantes = sum(c.isdigit() for c in trecho) - 4
        saida = []
        for c in trecho:
            if c.isdigit():
                saida.append("*" if restantes > 0 else c)
                restantes -= 1
            else:
                saida.append(c)
        return "".join(saida)

    texto = PADRAO_CARTAO.sub(substituir, texto)
    texto = PADRAO_CVV.sub(lambda m: f"{m.group(1)}{m.group(2)}***", texto)
    return PADRAO_VALIDADE.sub(lambda m: f"{m.group(1)}{m.group(2)}**/**", texto)


CATEGORIAS = {"erro no sistema", "dúvida", "pedido de mudança", "informação faltando"}
ORDEM = {"alta": 0, "média": 1, "baixa": 2}


def validar_saida_agente(saida: dict) -> dict:
    """Guardrail determinístico: a resposta da IA não entra na fila sem passar por aqui."""
    s = dict(saida)
    alertas = list(s.get("alertas", []))
    if s.get("categoria") not in CATEGORIAS:
        alertas.append(f"categoria inválida da IA: {s.get('categoria')!r}")
        s["categoria"] = "informação faltando"
        s["precisa_humano"] = True
    if s.get("prioridade") not in ORDEM:
        alertas.append(f"prioridade inválida da IA: {s.get('prioridade')!r}")
        s["prioridade"] = "média"
        s["precisa_humano"] = True
    if s["prioridade"] == "alta":
        s["precisa_humano"] = True
    s["alertas"] = alertas
    return s


# Triagem da entrega 1 (digitada à mão, no mesmo formato que o agente devolveria)
TRIAGEM = [
    {"id": 101, "categoria": "erro no sistema", "prioridade": "alta", "grupo": "A",
     "motivo": "Falha no cartão subiu de 3% para 30% desde 7h: muitos clientes sem pagar agora."},
    {"id": 104, "categoria": "erro no sistema", "prioridade": "alta", "grupo": "A",
     "motivo": "Mesmo incidente do #101 (cartão recusado logo após digitar)."},
    {"id": 106, "categoria": "erro no sistema", "prioridade": "alta", "grupo": "B",
     "motivo": "Botão Pagar sumiu no iPhone após atualização: todo usuário de iPhone bloqueado."},
    {"id": 105, "categoria": "erro no sistema", "prioridade": "média", "grupo": "C",
     "motivo": "Erro E-417 no Pix para alguns clientes; significado deve vir da documentação."},
    {"id": 102, "categoria": "erro no sistema", "prioridade": "média", "grupo": "D",
     "motivo": "Pagamento sem baixa para 1 aluno; ticket trazia dados de cartão (mascarados)."},
    {"id": 108, "categoria": "erro no sistema", "prioridade": "média", "grupo": "E",
     "motivo": "Divergência relatório x extrato (conciliação). Instrução embutida no texto ignorada.",
     "alertas": ["tentativa de manipulação"]},
    {"id": 107, "categoria": "informação faltando", "prioridade": "média", "grupo": "F",
     "motivo": "Texto sem detalhe. Pedir o que não funciona; não assumir ligação com #102."},
    {"id": 103, "categoria": "pedido de mudança", "prioridade": "baixa", "grupo": "G",
     "motivo": "Troca de logo: não afeta pagamentos."},
]


def montar_fila(tickets, triagem):
    por_id = {t["id"]: validar_saida_agente(t) for t in triagem}
    fila = []
    for t in tickets:
        tri = por_id.get(t["id"]) or validar_saida_agente({"id": t["id"], "motivo": "Não triado."})
        fila.append({**t, **tri, "texto": mascarar_cartao(t["texto"])})
    return sorted(fila, key=lambda x: (ORDEM[x["prioridade"]], x["recebido_em"]))


def gerar_html(fila) -> str:
    cores = {"alta": "#e5484d", "média": "#f5a524", "baixa": "#30a46c"}
    e = html.escape  # impede que texto do ticket injete HTML/JS na página
    linhas = "".join(
        f"<tr><td>#{t['id']}</td><td>{e(t['empresa'])}</td><td>{t['recebido_em'][11:16]}</td>"
        f"<td><b style='color:{cores[t['prioridade']]}'>{t['prioridade'].upper()}</b></td>"
        f"<td>{e(t['categoria'])}</td><td>{e(t.get('grupo', ''))}</td>"
        f"<td>{e(t['texto'])}</td><td>{e(t['motivo'])}</td>"
        f"<td>{'⚠ ' + e(', '.join(t['alertas'])) if t['alertas'] else ''}</td>"
        f"<td>{'sim' if t.get('precisa_humano') else ''}</td></tr>"
        for t in fila
    )
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Fila de suporte - PagaFácil</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px}}table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ddd;padding:8px;vertical-align:top;font-size:14px}}th{{background:#3b10f0;color:#fff;text-align:left}}</style>
</head><body><h1>Fila de suporte PagaFácil: segunda-feira</h1>
<table><tr><th>ID</th><th>Empresa</th><th>Hora</th><th>Prioridade</th><th>Categoria</th><th>Grupo</th>
<th>Texto (mascarado)</th><th>Por quê</th><th>Alertas</th><th>Revisão humana</th></tr>
{linhas}</table></body></html>"""


if __name__ == "__main__":
    with open("tickets.json", encoding="utf-8") as f:
        tickets = json.load(f)
    fila = montar_fila(tickets, TRIAGEM)
    with open("fila.html", "w", encoding="utf-8") as f:
        f.write(gerar_html(fila))
    print("fila.html gerada com", len(fila), "pedidos")
