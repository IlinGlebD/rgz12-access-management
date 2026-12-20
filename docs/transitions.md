# Заявка на доступ

| Код | Состояние | Смысл |
| --- | --- | --- |
| draft | Черновик | Сотрудник готовит данные и выбирает срок доступа. |
| manager_review | У руководителя | Руководитель оценивает обоснование и решает, как продолжить обработку. |
| revision | На доработке | Сотрудник исправляет данные по замечаниям или отменяет заявку. |
| parallel_review | Параллельная проверка | Владелец ИС и служба ИБ независимо фиксируют решения. |
| approved | Согласована | Получены два согласия, система может выдать доступ. |
| granted | Доступ выдан | Система зафиксировала выдачу доступа в учебной модели. |
| rejected | Отклонена | Руководитель отказал или после двух проверок выявлен хотя бы один отказ. |
| expired | Срок истёк | Система закрыла заявку по событию таймера руководителя. |
| cancelled | Отменена | Сотрудник прекратил обработку до отправки или при доработке. |

Начало — draft. При создании событие create имеет from_status = NULL. Конечные состояния — granted, rejected, expired, cancelled. Роль system моделирует таймер без проверки фактического времени. Ограничение для admin — учебное правило варианта.

## Переходы

| Состояние | Действие | Роль | Условие | Новое состояние |
| --- | --- | --- | --- | --- |
| draft | edit | employee | Переданы все пять полей | draft |
| draft | submit | employee | Уровень не admin или срок ≤ 30 дней | manager_review |
| draft | cancel | employee | Всегда | cancelled |
| manager_review | revise | manager | Указан комментарий | revision |
| revision | edit | employee | Переданы все пять полей | draft |
| revision | cancel | employee | Всегда | cancelled |
| manager_review | reject | manager | Всегда | rejected |
| manager_review | approve | manager | Всегда | parallel_review |
| manager_review | expire | system | Сигнал таймера 48 ч | expired |
| parallel_review | owner_review | owner | Первый ответ роли. Второго решения нет | parallel_review |
| parallel_review | owner_review | owner | Первый ответ роли. Оба за | approved |
| parallel_review | owner_review | owner | Первый ответ роли. Оба ответили, есть отказ | rejected |
| parallel_review | security_review | security | Первый ответ роли. Второго решения нет | parallel_review |
| parallel_review | security_review | security | Первый ответ роли. Оба за | approved |
| parallel_review | security_review | security | Первый ответ роли. Оба ответили, есть отказ | rejected |
| approved | grant | system | Всегда | granted |

Решение — approved или rejected. У каждой роли своё поле, до ответа там NULL. Условия «оба за» и «есть отказ» проверяются с учётом только что полученного решения. При повторном ответе той же роли до завершения второй проверки возвращается 422. После выхода из parallel_review повторная проверка недопустима (409). Условия в списке действий не вычисляются.
