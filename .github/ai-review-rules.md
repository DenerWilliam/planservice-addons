# Regras de revisão por IA (planservice-addons)

Este arquivo existe só na fork DenerWilliam/planservice-addons e orienta a
revisão por IA dos pull requests. Não deve ir para o repositório da Escodoo.

## Ambiente

- Odoo 18.0 Community. Não há módulos Enterprise: código que dependa deles é
  um problema.
- Módulos no padrão da OCA: um módulo por pasta na raiz do repositório, com
  `__manifest__.py`, `readme/`, `i18n/`, `security/`, `views/` e `tests/`.

## Odoo 18

- Listas usam `<list>`, não `<tree>`. Atributos `attrs` e `states` não existem
  mais: use `invisible`, `readonly` e `required` com expressões.
- Campos calculados: o `@api.depends` precisa cobrir tudo o que o cálculo lê.
  Campos `store=True` com dependência faltando ficam desatualizados.
- `name_get` não existe mais: use `_compute_display_name`.
- Textos para o usuário passam por `_()` (ou `self.env._`), com parâmetros
  nomeados, nunca com formatação antes da tradução.

## Segurança

- Todo modelo novo precisa de linha no `ir.model.access.csv`.
- `sudo()` só com motivo claro; nunca para contornar regra de acesso do usuário.
- SQL cru (`cr.execute`) só com parâmetros, nunca com f-string ou `%` no texto.
- Sem senhas, chaves ou dados de cliente no código ou nos dados de demo.
- Rotas de portal e controllers precisam checar acesso ao registro.

## Regras da Planservice

- A Planservice aloca pessoas por % do dia e não vende horas. Telas de
  lançamentos, tarefas, alocação e custo não devem mostrar quantidade de horas,
  só % do dia e % de capacidade. As horas continuam gravadas e entram no custo.
  Exceção: o simulador de honorários (`planservice_fee_simulator`), em que a HH
  é a unidade de venda do contrato.
- Os módulos `planservice_employers_calc*` são temporários, até a entrada do
  módulo financeiro. Evite criar dependências novas deles.

## Testes

- Mudança de regra de negócio sem teste correspondente é um ponto importante.
- Testes devem usar `TransactionCase` (ou similar) com `@tagged("post_install",
  "-at_install")` quando dependem de outros módulos instalados.
