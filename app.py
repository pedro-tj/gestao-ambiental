#!/usr/bin/env python3
"""Gestão Ambiental — programa local.

Roda 100% no computador: interface no navegador local, dados em SQLite.
Sem dependências externas (só a biblioteca padrão do Python 3.10+).

Uso:  python3 app.py            (abre http://localhost:8765)
      python3 app.py --porta 9000 --sem-navegador
"""
import argparse
import json
import sqlite3
import webbrowser
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

BASE = Path(__file__).resolve().parent
BANCO = BASE / "gestao-ambiental.db"

# Tabelas e colunas (mesma estrutura da versão Google Planilhas)
TABELAS = {
    "clientes": ["id_cliente", "razao_social", "cnpj", "municipio_uf",
                 "porte_potencial", "contato_principal", "email_cliente", "status"],
    "propostas": ["id_proposta", "cliente", "servico_solicitado", "valor_proposto",
                  "data_envio", "status", "motivo_perda"],
    "projetos": ["id_projeto", "cliente", "tipo_servico", "responsavel_tecnico",
                 "numero_art", "orgao_ambiental", "numero_processo",
                 "data_protocolo", "etapa_atual", "prazo_entrega"],
    "licencas": ["id_licenca", "cliente", "tipo_licenca", "numero_licenca",
                 "data_emissao", "data_vencimento", "descricao_condicionante",
                 "periodicidade", "proximo_prazo_condicionante", "status_condicionante"],
    "financeiro": ["id_lancamento", "data", "tipo", "categoria",
                   "cliente_projeto_vinculado", "valor", "status_pagamento"],
}
NUMERICAS = {"valor_proposto", "valor"}


def conectar(banco=BANCO):
    con = sqlite3.connect(banco)
    con.row_factory = sqlite3.Row
    return con


def criar_tabelas(con):
    for tabela, colunas in TABELAS.items():
        defs = ", ".join(f'"{c}" REAL' if c in NUMERICAS else f'"{c}" TEXT'
                         for c in colunas)
        con.execute(f'CREATE TABLE IF NOT EXISTS "{tabela}" '
                    f'(id INTEGER PRIMARY KEY AUTOINCREMENT, {defs})')
    con.commit()


def listar(con, tabela):
    linhas = con.execute(f'SELECT * FROM "{tabela}" ORDER BY id').fetchall()
    return [dict(l) for l in linhas]


def salvar(con, tabela, registro):
    colunas = [c for c in TABELAS[tabela] if c in registro]
    valores = [registro[c] if registro[c] != "" else None for c in colunas]
    if registro.get("id"):
        sets = ", ".join(f'"{c}" = ?' for c in colunas)
        con.execute(f'UPDATE "{tabela}" SET {sets} WHERE id = ?',
                    valores + [registro["id"]])
        rid = registro["id"]
    else:
        marcas = ", ".join("?" * len(colunas))
        nomes = ", ".join(f'"{c}"' for c in colunas)
        cur = con.execute(f'INSERT INTO "{tabela}" ({nomes}) VALUES ({marcas})', valores)
        rid = cur.lastrowid
    con.commit()
    return rid


def excluir(con, tabela, rid):
    con.execute(f'DELETE FROM "{tabela}" WHERE id = ?', (rid,))
    con.commit()


def status_licenca(data_vencimento, hoje=None):
    if not data_vencimento:
        return ""
    hoje = hoje or date.today()
    dias = (date.fromisoformat(data_vencimento) - hoje).days
    if dias < 0:
        return "VENCIDO"
    if dias < 30:
        return "CRÍTICO (< 30 dias)"
    if dias < 60:
        return "ALERTA (< 60 dias)"
    return "OK"


def status_prazo(prazo_entrega, etapa_atual, hoje=None):
    if not prazo_entrega:
        return ""
    if etapa_atual == "Concluído":
        return "Concluído"
    hoje = hoje or date.today()
    dias = (date.fromisoformat(prazo_entrega) - hoje).days
    if dias < 0:
        return "Atrasado"
    if dias <= 15:
        return "Atenção"
    return "No Prazo"


def dados_completos(con):
    dados = {t: listar(con, t) for t in TABELAS}
    hoje = date.today()
    for lic in dados["licencas"]:
        venc = lic.get("data_vencimento")
        lic["dias_para_vencer"] = (date.fromisoformat(venc) - hoje).days if venc else None
        lic["status_licenca"] = status_licenca(venc, hoje)
        prazo = lic.get("proximo_prazo_condicionante")
        lic["dias_para_condicionante"] = (date.fromisoformat(prazo) - hoje).days if prazo else None
    for proj in dados["projetos"]:
        proj["status_prazo"] = status_prazo(proj.get("prazo_entrega"),
                                            proj.get("etapa_atual"), hoje)
    return dados


def alertas(con, dias=30):
    """Licenças/condicionantes vencendo em até `dias` dias (ou vencidas)."""
    limite = date.today() + timedelta(days=dias)
    avisos = []
    for lic in listar(con, "licencas"):
        venc = lic.get("data_vencimento")
        if venc and date.fromisoformat(venc) <= limite:
            avisos.append({"tipo": "licenca", "cliente": lic.get("cliente"),
                           "descricao": f"{lic.get('tipo_licenca')} nº {lic.get('numero_licenca')}",
                           "data": venc, "status": status_licenca(venc)})
        prazo = lic.get("proximo_prazo_condicionante")
        if (prazo and date.fromisoformat(prazo) <= limite
                and lic.get("status_condicionante") != "Cumprida"):
            avisos.append({"tipo": "condicionante", "cliente": lic.get("cliente"),
                           "descricao": lic.get("descricao_condicionante"),
                           "data": prazo, "status": lic.get("status_condicionante")})
    return sorted(avisos, key=lambda a: a["data"])


def relatorio_cliente(con, nome):
    clientes = [c for c in listar(con, "clientes")
                if (c.get("razao_social") or "").lower() == nome.lower()]
    if not clientes:
        return None
    cliente = clientes[0]
    projetos = [p for p in listar(con, "projetos")
                if (p.get("cliente") or "").lower() == nome.lower()]
    for p in projetos:
        p["status_prazo"] = status_prazo(p.get("prazo_entrega"), p.get("etapa_atual"))
    licencas = [l for l in listar(con, "licencas")
                if (l.get("cliente") or "").lower() == nome.lower()]
    for l in licencas:
        l["status_licenca"] = status_licenca(l.get("data_vencimento"))
    return {"cliente": cliente, "projetos": projetos, "licencas": licencas,
            "emitido_em": date.today().isoformat()}


class Manipulador(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, obj, status=200):
        corpo = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _arquivo(self, caminho, tipo):
        if not caminho.exists():
            return self._json({"erro": "não encontrado"}, 404)
        corpo = caminho.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        rota = urlparse(self.path)
        if rota.path in ("/", "/index.html"):
            return self._arquivo(BASE / "static" / "index.html",
                                 "text/html; charset=utf-8")
        con = conectar()
        try:
            if rota.path == "/api/dados":
                return self._json(dados_completos(con))
            if rota.path == "/api/alertas":
                return self._json(alertas(con))
            if rota.path == "/api/relatorio":
                nome = parse_qs(rota.query).get("cliente", [""])[0]
                rel = relatorio_cliente(con, nome)
                if rel is None:
                    return self._json({"erro": "cliente não encontrado"}, 404)
                return self._json(rel)
            return self._json({"erro": "rota desconhecida"}, 404)
        finally:
            con.close()

    def do_POST(self):
        rota = urlparse(self.path).path
        tamanho = int(self.headers.get("Content-Length", 0))
        try:
            corpo = json.loads(self.rfile.read(tamanho) or b"{}")
        except json.JSONDecodeError:
            return self._json({"erro": "JSON inválido"}, 400)
        tabela = corpo.get("tabela")
        if tabela not in TABELAS:
            return self._json({"erro": "tabela desconhecida"}, 400)
        con = conectar()
        try:
            if rota == "/api/salvar":
                rid = salvar(con, tabela, corpo.get("registro", {}))
                return self._json({"ok": True, "id": rid})
            if rota == "/api/excluir":
                excluir(con, tabela, corpo.get("id"))
                return self._json({"ok": True})
            return self._json({"erro": "rota desconhecida"}, 404)
        finally:
            con.close()


def main():
    parser = argparse.ArgumentParser(description="Gestão Ambiental (local)")
    parser.add_argument("--porta", type=int, default=8765)
    parser.add_argument("--sem-navegador", action="store_true")
    args = parser.parse_args()
    con = conectar()
    criar_tabelas(con)
    avisos = alertas(con)
    con.close()
    servidor = ThreadingHTTPServer(("127.0.0.1", args.porta), Manipulador)
    url = f"http://localhost:{args.porta}"
    print(f"🌿 Gestão Ambiental rodando em {url}")
    print(f"   Banco de dados: {BANCO} (copie esse arquivo para fazer backup)")
    if avisos:
        print(f"   ⚠️  {len(avisos)} licença(s)/condicionante(s) vencendo em até 30 dias!")
    print("   Ctrl+C para encerrar.")
    if not args.sem_navegador:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrado.")


if __name__ == "__main__":
    main()
