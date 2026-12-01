# security tests — не первая

дата: 2026-12-02. все атаки против локального dev-стека (свои тестовые аккаунты
с сессиями, созданными напрямую в бд). прод — только read-only проверки
(конфигурация, порты, заголовки, tls-поведение).

## csrf
- POST комментарий с origin https://evil.example → 403 ✔
- POST logout с чужим origin → 403 ✔
- POST без origin (не-браузерный клиент) → 201 (ожидаемое поведение) ✔
- SameSite=Lax + OriginCheck работают вместе ✔

## xss
- stored: комментарий с `<script>alert(1)</script><img src=x onerror=alert(2)>`
  сохранён, в api возвращается как текст ✔
- dom: рендер страницы истории в chromium — script-элементов 0, img с
  onerror 0, пейлоад виден как текст ✔
- dangerouslySetInnerHTML в кодовой базе отсутствует (grep) ✔

## sqli
- `q=' OR 1=1--` → 200, без раскрытия всех строк (фильтр не срабатывает) ✔
- `q=ada'; DROP TABLE stories;--` → 200, total 18 на месте ✔
- `q=%'` → 200 ✔
- `q=' UNION SELECT email FROM auth_identities--` → 403 (honeypot) ✔
- null-байт `q=%00` → 200 (sanitize) ✔
- на прод: те же классы пейлоадов ловит honeypot/экранирование ✔

## idor / bola
- DELETE чужого комментария → 403 ✔
- DELETE несуществующего → 404 ✔
- POST read чужого уведомления: данные не менялись (у владелицы осталось
  непрочитанным), до фикса 204 → после фикса 404 ✔

## bfla
- user-role: POST publish → 403, POST ban → 403, POST badge grant → 403 ✔
- /admin/story/list: гость → redirect /login (302 цепочка), user → 403,
  moderator → 200 с интерфейсом панели ✔

## race conditions
- до фикса: 5 параллельных PUT подписки → `204 500 500 500 500` ✖
- до фикса: 5 параллельных PUT избранного → `204 500 500 500 500` ✖
- после фикса: 5/5 → `204 204 204 204 204` ✔, строка в бд ровно одна ✔
- вперемешку 3×DELETE + 2×PUT → все 204 ✔
- 5 параллельных POST комментариев → все 201 (дубликаты текста допустимы
  бизнес-логикой, unique нет) ✔

## rate limit
- 12 последовательных POST комментариев: 201×3, затем 429×9 ✔

## инфраструктура
- ss -tlnp на проде: наружу только 22/80/443; db/api/web не опубликованы ✔
- docker inspect: cap_drop ALL + no-new-privileges на всех сервисах, api от
  appuser ✔
- /opt/notfirst/.env.prod — 600 root ✔
- host header evil.com через ip → 308 на канонический домен (прокси не
  подменяется) ✔; sni-несовпадение на tls → отказ ✔
- docs/redoc/openapi выключены в production ✔

## зависимости
- pip-audit (backend): no known vulnerabilities ✔
- pnpm audit (frontend): до — 3 critical + 3 moderate (tinypool/cross-spawn/
  vitest, все dev-only); после overrides — 0 critical, 3 moderate (vitest
  mocker, dev-only) ✔

## после фиксов — общий прогон
- backend pytest: 121 passed (+3 новых регрессионных)
- ruff check: чисто
- frontend vitest: 11 passed; eslint: 0 errors
