# Физика эспрессо — навык для ИИ-агента

Консультант по эспрессо на основе книги Jonathan Gagné, *The Physics of Espresso* (Scott Rao, 2025, ISBN 979-8-3507-4773-7). Помогает настроить шот, выбрать оборудование, подобрать рецепт и воду, сохранить зерно и посчитать экстракцию.

Навык отделяет измеренное от предположений, ссылается на страницы и предлагает одно изменение за раз.

## Установка в Claude Code

```
git clone https://github.com/Tom-Opencart/espresso-physics-dial-in.git ~/.claude/skills/espresso-physics
```

Навык включается сам, когда речь заходит об эспрессо, или по команде `/espresso-physics`. Пример вопроса: «18 г → 38 г за 19 секунд, светлая обжарка, кисло».

## Что внутри

| Файл | О чём |
|---|---|
| [SKILL.md](SKILL.md) | порядок работы, правила ответа |
| [diagnostics.md](references/diagnostics.md) | вкус, поток, осмотр таблетки, крема |
| [parameters.md](references/parameters.md) | доза, соотношение, помол, температура, давление |
| [recipes.md](references/recipes.md) | профили и напитки |
| [grinding.md](references/grinding.md) | кофемолка, жернова, RDT |
| [puck-prep.md](references/puck-prep.md) | WDT, темперовка, корзины, фильтры |
| [machine.md](references/machine.md) | температура, насосы, зазор над таблеткой |
| [water.md](references/water.md) | накипь, коррозия, рецепт воды |
| [storage.md](references/storage.md) | отлёжка, заморозка |
| [theory.md](references/theory.md) | экстракция, закон Дарси, крема |
| [evidence.md](references/evidence.md) | надёжность данных, ошибки перевода, пересчёт страниц |

## Калькулятор

Python 3.10+, без зависимостей.

```
python scripts/espresso.py ey --dose 18 --bev 40 --tds 9.2
python scripts/espresso.py mix --khco3 80
python scripts/espresso.py compare shots.csv --group method --value time
python tests/test_espresso.py
```

Команда `find` ищет по тексту книги. Текста здесь нет: укажите свой файл в переменной `ESPRESSO_BOOK_TXT`. Перед каждой страницей в нём должна стоять строка `--- PDF-страница N ---`.

## Источник и ограничения

- Навык написан по русскому изданию. Ссылки `[с. N]` — страницы русского PDF, таблица пересчёта в печатные номера есть в [evidence.md](references/evidence.md).
- Проценты из опытов относятся к конкретному оборудованию и не обещают такого же результата у вас.
- Требования производителя машины к воде важнее советов навыка.
- Проект неофициальный, не связан с автором и издателем. Здесь только самостоятельный пересказ, текста и графиков книги нет. [Книга у издателя](https://www.scottrao.com/products/poe).

Прежняя версия навыка (28.10.2026) доступна в истории репозитория.