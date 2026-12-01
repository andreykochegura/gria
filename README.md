### GRIA - Genetic Risk Interpreter and Analysator

[![CI](https://github.com/andreykochegura/gria/actions/workflows/CI.yml/badge.svg)](https://github.com/andreykochegura/gria/actions/workflows/CI.yml)
[![Coverage](https://codecov.io/gh/andreykochegura/gria/branch/master/graph/badge.svg)](https://codecov.io/gh/andreykochegura/gria)
![With AI](https://img.shields.io/badge/With-AI-red?style=flat)

Тестовое на вакансию биоинформатика-разработчика.

### Требования
python 3.13

### Запуск
``` bash
pip install uv
git clone https://github.com/andreykochegura/gria.git
cd gria
uv run gria example.xlsx
```

### Допущения, проблемы, обработка

Мягкая валидация - по возможности не падаем, но показываем только то, что смогли посчитать.
Ошибки и варнинги в stderr, результаты в stdout.
За производительностью не гнался ради контроля и вербозности.
Реальные вклады генотипов не оценивал, как и соответствие генов rsID, номерам хромосом и аллелям, потому что задача модельная.

Что обнаружил:

1. Вкладка "Варианты": гомозиготные генотипы палиндромных аллелей исключаются из расчётов -> warning в stderr.
2. Вкладка "Вклады": дубль -> error в stderr, использовал первый.
3. Вкладка "Пороги": "риск в пределах нормы нарушения" - не по русски, но оставил, как есть.
4. Вкладка "Образцы": 
    * Образец S02 генотип GPX1 rs1050450 - результат мог быть получен по обратной цепи -> warning в stderr, заменил A/G на T/C.
    * Образец S03 генотип G6PD rs1050828 - X-сцепленный диплоидный генотип у мужчины -> error в stderr, генотип не участвует в расчёте.
    * ПРОВЕРИТЬ - захардкодил, приводит к "Недостаточно данных" для признака, к которому относится, и выводит warning в stderr.
    * Битые, некорректные, мусорные и пустые генотипы выводятся в stderr как error и исключаются из расчётов.
