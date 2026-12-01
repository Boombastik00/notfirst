# security audit report — не первая

дата: 2026-12-02
среда: dev (docker compose, localhost:3000/8000) + read-only проверки прода
метод: DISCOVER → ANALYZE → ATTACK → VERIFY → FIX → RETEST → HARDEN
стек: fastapi + sqlalchemy 2.0 async + postgres 16, next.js 15, caddy 2, docker

## итог

| класс | проверено | подтверждено проблем | исправлено |
|---|---|---|---|
| csrf | 4 вектора | 0 | — |
| xss | stored, dom | 0 | — |
| sqli | 8 пейлоадов | 0 | — |
| idor/bola | 4 вектора | 0 (один илиак → усилен) | 1 |
| bfla | 3 вектора | 0 | — |
| race conditions | 3 сценария | **1 (high)** | 1 |
| rate limit | 1 | 0 | — |
| инфраструктура | порты/caps/env/host-header/tls | 0 | — |
| зависимости | pip-audit + pnpm audit | **3 critical (dev-only)** | 3 |

подтверждённых critical/high в прод-поверхности: **0 после фиксов**.

## находки

### nf-001 · race condition → 500 на идемпотентных операциях
- класс: cwe-362 (race condition), cwe-703 (неправильная обработка исключений)
- критичность: **high** (доступна любой вошедшей, дестабилизирует api)
- где: `app/services/subscriptions.py` (subscribe), `app/services/favorites.py` (add_favorite)
- причина: два параллельных PUT проходят проверку «existing is None» одновременно,
  оба делают INSERT, второй ловит IntegrityError на общем коммите эндпоинта → 500
- эксплуатация подтверждена: 5 параллельных PUT → `204 500 500 500 500` (подписки),
  `204 500 500 500 500` (избранное). целостность данных не нарушалась (composite pk
  защищал), но 4 из 5 запросов роняли сервер ошибкой
- фикс: flush() с перехватом IntegrityError внутри сервиса — дубль откатывается
  и трактуется как идемпотентный повтор (204), уведомление не дублируется
- регрессионный тест: `tests/test_race_conditions.py::test_concurrent_subscribe_is_idempotent`,
  `test_concurrent_favorite_is_idempotent` (asyncio.gather × 3, все 204 + ровно одна строка)
- повторная атака: 5/5 подписок `204 204 204 204 204`, 5/5 избранного `204 204 204 204 204`,
  вперемешку delete+put тоже все 204, подписка ровно одна
- остаточный риск: низкий. гонки на уведомлениях при публикации (batch) не
  конфликтуют (нет unique на user_id+kind)

### nf-002 · тихий 204 на чужом уведомлении (idor-оракул)
- класс: cwe-639 (authorization bypass через id)
- критичность: **low** (тихая согласие-оракул: 204 на чужое существующее id vs 204
  на несуществующее — по времени/логам можно прощупать чужие id)
- где: `app/api/v1/endpoints/notifications.py` (read_one)
- причина: mark_read фильтрует по user_id (чужое не менялось — подтверждено), но
  эндпоинт всегда отвечал 204 независимо от результата
- фикс: 404 «событие не найдено» когда mark_read ничего не обновил
- регрессионный тест: `test_read_notification_of_other_returns_404`
- повторная атака: `POST /notifications/999999/read` → 404
- примечание: сама авторизация чужих уведомлений НЕ была сломана — проверено
  живьём (уведомление B осталось непрочитанным после попытки A)

### nf-003 · уязвимые dev-зависимости (3 critical + 3 moderate)
- класс: известные CVE/GHSA
- критичность: **medium в контексте проекта** (пакеты не входят в прод-бандл:
  tinypool/cross-spawn/vitest — тестовые и линт-тулзы; эксплойт требует локального
  запуска тестов на злом репозитории)
- где: `frontend/package.json` (devDependencies): tinypool 1.1.1
  (ghsa-5gmw-xhrv-c9v3, ghsa-85c8-ppgw-ccpr — prototype pollution → RCE),
  cross-spawn 7.0.6 (ghsa-ghv9-86vm-4v8m — command injection, windows-only)
- фикс: overrides в `pnpm-workspace.yaml` → tinypool >=2.1.2, cross-spawn >=7.1.0;
  pnpm install; тесты 11 passed
- повторная проверка: `pnpm audit` → 0 critical, 0 high (осталось 3 moderate
  в vitest@3.2.7 mocker — чисто dev, не патчатся без мажорного апгрейда vitest 4+
  который требует node 22)
- остаточный риск: низкий, задокументирован

## что проверено и не сломано (выборка)

- **csrf**: OriginCheck + SameSite=Lax cookie — чужой origin на POST комментария и
  logout → 403; без origin (не-браузер) → 201 как задумано
- **xss**: stored-пейлоад `<script><img onerror>` в комментарии сохраняется и
  рендерится как текст; в dom 0 script-элементов, 0 img с onerror (react
  экранирует); dangerouslySetInnerHTML в коде отсутствует
- **sqli**: bound-параметры везде; пейлоады `' OR 1=1--`, `DROP TABLE`, `%'`, `UNION`
  → 200 без эффекта, 18 демо-историй на месте; null-байт `%00` → 200 (sanitize_query)
- **idor/bola**: чужой комментарий удалить → 403; несуществующий → 404; чужое
  уведомление не читается (см. nf-002)
- **bfla**: user-role на publish/ban/badge → 403 везде; admin-панель: гость →
  redirect на /login, user → 403, moderator → 200
- **аутентификация**: токены 256-bit urlsafe, в бд только sha256-хэши; угнать
  сессию утечкой бд нельзя; бан отзывает сессии и блокирует повторный вход
- **oauth**: state+nonce через подписанную state-cookie, редирект только на
  фиксированный callback (redirect_uri формируется от base_url, не от запроса)
- **rate limit**: 12 быстрых комментариев → 201×3 + 429×9
- **инфраструктура прода**: наружу только 22/80/443; db/api/web порты не
  опубликованы; .env.prod 600 root; все контейнеры cap_drop ALL +
  no-new-privileges; api работает от appuser; host-header подмена через ip →
  caddy 308 на канонический домен (не проходит), sni-несовпадение tls отклоняется
- **secret-гигиена**: gitleaks в ci по всей истории; в git-истории секретов нет;
  прод-секреты не в репо
- **honeypot**: sql-подписи сканеров ловятся до приложения (403 + рикролл)

## hardening-заметки (без изменений кода)

- sqladmin column_formatters выводят user_id как ссылку /u/{id} — разметка
  markupsafe.Markup с target=_blank rel=noopener — safe
- CSP допускает unsafe-inline в style (не в script) — осознанный компромисс
  вёрстки без css-файлов; script-src только 'self'
- notifications payload — jsonb из кода (slug/title/actor_name), пользовательский
  ввод туда не попадает напрямую (имена из профиля проходят через react-экранирование
  на фронте)

## вывод

поверхность атаки уменьшена: единственная подтверждённая high-уязвимость (race
condition) закрыта и прикрыта регрессионными тестами; idor-оракул устранён;
dev-цепочка зависимостей очищена от critical. повторные атаки по всем векторам
пройдены. полный прогон: backend 121 passed, frontend 11 passed, ruff/eslint
чистые.

утверждать «zero-day отсутствуют» нельзя — конечный набор проверок этого не
доказывает. непроверенные области перечислены в SECURITY_RESIDUAL_RISKS.md.
