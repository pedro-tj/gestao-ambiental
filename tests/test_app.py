import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app


def banco_teste():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    app.criar_tabelas(con)
    return con


def test_crud_cliente():
    con = banco_teste()
    rid = app.salvar(con, "clientes", {"razao_social": "Empresa X", "status": "Ativo"})
    assert app.listar(con, "clientes")[0]["razao_social"] == "Empresa X"
    app.salvar(con, "clientes", {"id": rid, "razao_social": "Empresa Y"})
    assert app.listar(con, "clientes")[0]["razao_social"] == "Empresa Y"
    app.excluir(con, "clientes", rid)
    assert app.listar(con, "clientes") == []


def test_status_licenca():
    hoje = date(2026, 12, 13)
    assert app.status_licenca("2026-12-01", hoje) == "VENCIDO"
    assert app.status_licenca("2026-12-20", hoje) == "CRÍTICO (< 30 dias)"
    assert app.status_licenca("2027-01-25", hoje) == "ALERTA (< 60 dias)"
    assert app.status_licenca("2027-06-01", hoje) == "OK"
    assert app.status_licenca(None, hoje) == ""


def test_status_prazo():
    hoje = date(2026, 12, 13)
    assert app.status_prazo("2026-12-01", "Campo", hoje) == "Atrasado"
    assert app.status_prazo("2026-12-20", "Campo", hoje) == "Atenção"
    assert app.status_prazo("2027-02-01", "Campo", hoje) == "No Prazo"
    assert app.status_prazo("2026-12-01", "Concluído", hoje) == "Concluído"


def test_alertas_e_relatorio():
    con = banco_teste()
    app.salvar(con, "clientes", {"razao_social": "Empresa X"})
    venc = (date.today() + timedelta(days=10)).isoformat()
    app.salvar(con, "licencas", {
        "cliente": "Empresa X", "tipo_licenca": "LO", "numero_licenca": "123",
        "data_vencimento": venc, "descricao_condicionante": "Enviar relatório",
        "proximo_prazo_condicionante": venc, "status_condicionante": "Pendente"})
    avisos = app.alertas(con)
    assert len(avisos) == 2
    rel = app.relatorio_cliente(con, "Empresa X")
    assert rel["cliente"]["razao_social"] == "Empresa X"
    assert rel["licencas"][0]["status_licenca"] == "CRÍTICO (< 30 dias)"
    assert app.relatorio_cliente(con, "Inexistente") is None
