# 🌿 Gestão Ambiental (local)

Programa local de gestão para consultoria ambiental: comercial → projetos/
licenciamento → condicionantes/prazos → financeiro → relatório do cliente.
Roda 100% no computador, sem internet e sem depender de conta Google.

## Como rodar

Requer apenas Python 3.10 ou mais novo (sem instalar nada):

```bash
python3 app.py
```

Abre a interface em http://localhost:8765 no navegador.
Opções: `--porta 9000`, `--sem-navegador`.

No Windows, se o comando for `python` em vez de `python3`, use `python app.py`.

## O que tem

- **Dashboard** com cartões: projetos ativos/atrasados, licenças vencendo,
  condicionantes atrasadas, faturamento do mês, a receber, propostas abertas
- **Clientes, Propostas, Projetos, Licenças/Condicionantes e Financeiro**
  com cadastro, edição, exclusão e busca
- **Status automáticos**: licença VENCIDO / CRÍTICO (< 30 dias) /
  ALERTA (< 60 dias) / OK; projeto Atrasado / Atenção / No Prazo / Concluído
- **Relatório do cliente** (botão 📄 na lista de clientes): abre página
  pronta para imprimir ou salvar em PDF
- Ao iniciar, o terminal avisa se há licenças/condicionantes vencendo
  em até 30 dias

## Dados e backup

Tudo fica no arquivo `gestao-ambiental.db` (SQLite) ao lado do `app.py`.
Backup = copiar esse arquivo. Para começar do zero, apague-o (o programa
recria vazio). O banco **não** vai para o GitHub (está no `.gitignore`).

## Testes

```bash
python3 -m pytest tests/
```

## Estrutura

- `app.py` — servidor local + banco SQLite (só biblioteca padrão)
- `static/index.html` — interface (menu lateral, dashboard, formulários)
- `tests/test_app.py` — testes de CRUD, status, alertas e relatório

Autor: Pedro Bezerra. Licença: GPL-3.0.
