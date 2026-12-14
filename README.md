# simpleLED Cloud для Home Assistant OS

[Добавить репозиторий в Home Assistant](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FiBokaPT%2Fsimpleled-cloud)

1. Выберите нужный сервер Home Assistant и подтвердите добавление. Для ручного добавления в магазине приложений используйте `https://github.com/iBokaPT/simpleled-cloud`.
2. В магазине найдите **simpleLED Cloud**, нажмите «Установить», затем «Запустить» и «Открыть веб-интерфейс».
3. Получите код в карточке объекта в кабинете simpleLED Cloud и введите его в приложении в течение 10 минут.

Версия 0.5.0 предназначена для тестирования на aarch64 и amd64. Для подключения требуется совместимая версия облачного сервиса. Удалённый доступ по умолчанию выключен.

[Инструкция · English · Português](simpleled_cloud/DOCS.md) · [Сторонние компоненты](simpleled_cloud/NOTICE.md)

Для настройки при ошибке 400 доступен [экспериментальный помощник](simpleled_proxy_setup/README.md). Он получает права администратора HA при запуске. Установите его отдельно, если необходимо, и удалите после проверки.
