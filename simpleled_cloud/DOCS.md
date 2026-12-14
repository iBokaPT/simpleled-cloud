# simpleLED Cloud

## Если требуется настройка удалённого доступа

Экспериментальная настройка для Home Assistant OS с Core 2026.12.x и внутренним HTTP на порту 8123. Нужен запасной вход через HTTPS, браузер и актуальная резервная копия. Не меняйте настройки сети параллельно.

Для проверки без изменений нажмите «Настроить доступ» → «Только проверить» и войдите в Home Assistant. Дождитесь результата и завершения отзыва сессии.

1. Откройте ссылку из кабинета. Если вход работает, настройка не нужна. При ошибке 400 в течение десяти минут откройте simpleLED Cloud через запасной вход и нажмите «Настроить доступ».
2. Раскройте «Исправить ошибку 400». Сверьте имя объекта и предлагаемый адрес. Только с согласия владельца нажмите «Разрешить настройку и перезапуск» и войдите в Home Assistant как администратор. До входа можно закрыть вкладку. После входа дождитесь завершения операции.
3. Браузер сверит свежую ошибку, настройки и адрес. При совпадении он добавит один адрес приложения, сохранит остальные правила и запросит перезапуск. Оба входа временно отключатся.
4. После запуска проверьте запасной вход и новую ссылку. Если оба работают, подтвердите изменения в Home Assistant в течение пяти минут. Иначе дождитесь отката. При разрыве связи не повторяйте применение, пока не проверите результат.

Авторизация даёт странице права вошедшего администратора. Браузер запрашивает отзыв временной сессии после попытки. Если вкладка закрылась раньше или отзыв не подтверждён, проверьте сеансы в профиле Home Assistant → Безопасность и удалите сеанс настройки simpleled-cloud. Основному приложению постоянные права администратора не предоставляются.

## Обновление с 0.3.x

Проверьте запасной вход, сохраните резервную копию и обновите приложение на месте. После запуска откройте веб-интерфейс и проверьте имя объекта. Повторная привязка не требуется при сохранённых данных приложения.

## Русский

1. Установите приложение, нажмите «Запустить» и «Открыть веб-интерфейс». Проверьте автозагрузку. Для перезапуска при сбоях включите Watchdog.
2. В кабинете simpleLED Cloud откройте «Объекты» → «Добавить сервер HA». Если карточка уже есть, используйте «Новый код» в ней.
3. Подтвердите установку и получите код. За 10 минут введите его в открытом приложении и нажмите «Подключить». Поле очистится автоматически. Сверьте название сервера.
4. Для переноса сначала отключите доступ и дождитесь подтверждения. Отвяжите сервер в прежней карточке. После следующего отклика введите код другой карточки.

Разрешайте удалённый доступ только с согласия владельца. Включите его в конфигурации приложения и перезапустите приложение. Затем подтвердите доступ в кабинете, если он доступен для вашего объекта. Дождитесь появления адреса. Не копируйте данные приложения между серверами.

## English

Install, start and open the web UI. Check startup and enable Watchdog for recovery. In simpleLED Cloud choose Add HA server or request a new code in the existing card. Confirm installation. Enter the code in the app within 10 minutes and select Connect. The field clears automatically. Check the server name.

For remote access, obtain owner consent, enable access in app settings, restart the app and confirm in the dashboard when available. To pair again, disable access, wait for confirmation, unpair the old card and enter a new code after the next heartbeat. Never copy app data between servers.

## Português

Instale, inicie e abra a interface web. Verifique o arranque automático e ative o Watchdog para recuperação. No simpleLED Cloud, escolha Adicionar servidor HA ou peça um novo código na ficha existente. Confirme a instalação. Introduza o código na aplicação em 10 minutos e selecione Ligar. O campo é limpo automaticamente. Confirme o nome do servidor.

Para acesso remoto, obtenha autorização do proprietário, ative o acesso na configuração, reinicie a aplicação e confirme na conta quando disponível. Para voltar a associar, desative o acesso, aguarde a confirmação, desassocie a ficha anterior e use outro código após o próximo contacto. Não copie dados entre servidores.
