# security remediation — не первая

дата: 2026-12-02. все изменения — fix первопричины, без обходных путей.

## fix 1 · race condition на идемпотентных PUT (nf-001, high)

**app/services/subscriptions.py** — subscribe():
- добавлен `await db.flush()` с перехватом `IntegrityError` сразу после `db.add()`
- при конфликте (параллельный дубль успел первым): `await db.rollback()` и тихий
  возврат — операция остаётся идемпотентной, уведомление авторке не дублируется

**app/services/favorites.py** — add_favorite():
- тот же паттерн: flush + IntegrityError → rollback → return
- уведомление авторке «историю сохранили» шлётся только после успешного flush

почему так: проверка «existing is None» + INSERT в одной транзакции не защищает
от параллелизма — конкурентный запрос проходит ту же проверку до коммита.
unique-констрейнт (composite pk) — единственный арбитр; его нарушение теперь
перехватывается в точке вставки, а не падает 500-м на общем коммите.

## fix 2 · 404 на чужое/несуществующее уведомление (nf-002, low)

**app/api/v1/endpoints/notifications.py** — read_one():
- mark_read возвращает bool; при False (ничего не обновлено — чужое или
  несуществующее id) ответ 404 «событие не найдено» вместо безусловного 204
- ранее фильтр по user_id защищал сами данные, но безусловный 204 позволял
  использовать эндпоинт как переборный оракул id

## fix 3 · dev-зависимости (nf-003)

**frontend/pnpm-workspace.yaml**:
```yaml
overrides:
  tinypool: ">=2.1.2"    # ghsa-5gmw-xhrv-c9v3, ghsa-85c8-ppgw-ccpr
  cross-spawn: ">=7.1.0" # ghsa-ghv9-86vm-4v8m
```
после `pnpm install`: критических 0 (было 3), vitest 11 passed.

## регрессионные тесты

**backend/tests/test_race_conditions.py** (новый, 3 теста):
- `test_concurrent_subscribe_is_idempotent` — asyncio.gather 3×PUT: все 204,
  ровно одна строка в бд, уборка за собой
- `test_concurrent_favorite_is_idempotent` — то же для избранного
- `test_read_notification_of_other_returns_404` — чужое/несуществующее id → 404

итог прогона: **121 passed** (было 118), ruff чист.
