# tg бот для отслеживания цен

Курсовая работа по проектированию информационных систем  
Толмачев Василий, ИПС511-9

## О проекте

Когда человек хочет купить товар подешевле, ему приходится периодически открывать сайт магазина и проверять, не появилась ли скидка. Бот делает эту проверку за него.

Пользователь отправляет ссылку на товар, бот сохраняет его название и цену. Затем самостоятельно открывает страницу через заданный интервал. Если стоимость изменилась, приходит сообщение со старой и новой ценой, разницей и ссылкой на товар.

Например, при снижении цены видеокарты с 45 000 до 41 000 рублей пользователь мог бы сразу узнать об экономии 4 000 рублей. В текущей версии получение цен проверено на учебном интернет-магазине [Books to Scrape](https://books.toscrape.com/). Другие магазины пока не поддерживаются.

## Архитектура

Приложение написано на python. В нём есть бот, отдельный HTTP API и PostgreSQL. Бот получает сообщения через готовый Telegram Bot API. Собственный API на FastAPI нужен для работы с товарами через HTTP и проверки операций создания, чтения, изменения и удаления.

- aiogram принимает сообщения и вызывает нужные функции бота. Он использует long polling: пока бот запущен, программа отправляет запросы getUpdates к telegram и получает новые сообщения. Для отправки ответа используется sendMessage.
- ProductParser открывает страницу товара через requests и разбирает полученный HTML с помощью BeautifulSoup. HTML — это разметка веб-страницы. Парсинг здесь означает поиск нужных полей в этой разметке: названия, цены и валюты. Сам парсер данные не хранит.
- ProductRepository получает и сохраняет данные через SQLAlchemy. Это библиотека, которая связывает классы python с таблицами PostgreSQL, по назначению похожа на Entity Framework Core в .NET.
- Monitor запускается в отдельной асинхронной задаче, периодически получает актуальные цены и отправляет уведомления. Пока он работает, бот может отвечать пользователю. Операции, которые ждут ответ сайта или базы, выносятся через asyncio.to_thread в отдельный поток, чтобы не блокировать обработку сообщений.
- Alembic создаёт таблицы и применяет изменения структуры БД. Docker Compose запускает компоненты приложения в контейнерах.

На схеме ProductParser и ProductRepository показаны как общие части кода. Это не отдельные контейнеры: те же модули используются ботом и API.

```mermaid
flowchart LR
    U["Пользователь"] <-->|"Сообщения"| T["Telegram Bot API"]
    subgraph D["Docker Compose"]
        subgraph B["Контейнер bot"]
            H["main.py: aiogram и меню"]
            M["Monitor: повторная проверка"]
            H -->|"Запускает задачу asyncio"| M
        end
        subgraph AP["Контейнер api"]
            A["FastAPI: создание, чтение, изменение, удаление"]
        end
        P["ProductParser: чтение HTML"]
        R["ProductRepository: работа с БД"]
        DB[("PostgreSQL")]
        MG["migrate: Alembic"]
        H --> P
        H --> R
        M --> P
        M --> R
        A --> P
        A --> R
        R <-->|"SQLAlchemy + psycopg"| DB
        MG -->|"Создание и изменение таблиц"| DB
    end
    W["Swagger / HTTP-клиент"] <-->|"HTTP + ключ"| A
    T <-->|"getUpdates / sendMessage"| H
    M -->|"sendMessage при изменении"| T
    P <-->|"HTTP GET / HTML"| S["books.toscrape.com"]
```

## Диаграмма деятельности

На схеме подробно показан один из основных сценариев — добавление товара через меню. Остальные действия (проверка цены, список, история, удаление и помощь) выполняются своими обработчиками. Если при добавлении не удалось получить цену или товар уже сохранён, бот сообщает об этом, а пользователь может выбрать действие заново. Ромбы обозначают условия, прямоугольники — действия.

```mermaid
flowchart TD
    S([Начало]) --> A["Команда /start"]
    A --> B["Регистрация в БД"]
    B --> C{"Регистрация успешна?"}
    C -->|Нет| E["Сообщение об ошибке"]
    E --> A
    C -->|Да| F["Главное меню"]
    F --> G{"Добавить товар?"}
    G -->|Нет| L["Другое действие из меню"]
    L --> F
    G -->|Да| H["Запросить ссылку"]
    H --> I{"Пользователь отменил действие?"}
    I -->|Да| F
    I -->|Нет| J["Получить название, цену и валюту"]
    J --> K{"Данные получены?"}
    K -->|Нет| X["Сообщение об ошибке"]
    K -->|Да| V{"Товар уже добавлен?"}
    V -->|Да| Y["Сообщение о повторном добавлении"]
    V -->|Нет| Z["Сохранить товар и первую цену"]
    Z --> R{"Сохранение успешно?"}
    R -->|Нет| X
    R -->|Да| N["Подтвердить добавление"]
    X --> F
    Y --> F
    N --> F
```

## UML-диаграмма классов

Основные классы программы. User, Product и PriceHistory наследуются от Base — базового класса SQLAlchemy для моделей БД. ProductInfo хранит данные, полученные со страницы, а ProductRepository работает с таблицами. Monitor использует оба компонента для повторной проверки цен.

Связь «1 к 0..*» означает, что один пользователь может хранить несколько товаров, а у одного товара может быть несколько записей о цене. Пунктирная стрелка означает использование другого класса, а не наследование.

```mermaid
classDiagram
    direction TB
    class Base {
        <<DeclarativeBase>>
    }
    class User {
        +int id
        +int telegram_id
        +username
    }
    class Product {
        +int id
        +int user_id
        +str name
        +str url
        +Decimal current_price
        +str currency
        +datetime checked_at
    }
    class PriceHistory {
        +int id
        +int product_id
        +Decimal price
        +datetime checked_at
    }
    class ProductInfo {
        +str name
        +Decimal price
        +str currency
    }
    class ProductParser {
        +get_product_info(url) ProductInfo
        +extract_product_info(html) ProductInfo
    }
    class ProductRepository {
        +register(telegram_id, username)
        +add_product(telegram_id, username, url, info)
        +get_products(telegram_id)
        +get_product(telegram_id, product_id)
        +update_product(telegram_id, product_id, name)
        +remove_product(telegram_id, product_id)
        +get_history(telegram_id, product_id)
        +get_tracked_products()
        +update_price(product_id, new_price)
    }
    class Monitor {
        +check_prices(bot)
        +run(bot, interval)
    }
    Base <|-- User
    Base <|-- Product
    Base <|-- PriceHistory
    User "1" --> "0..*" Product : владеет
    Product "1" --> "0..*" PriceHistory : имеет историю
    ProductParser ..> ProductInfo : возвращает
    ProductRepository ..> ProductInfo : принимает
    ProductRepository ..> User : сохраняет
    ProductRepository ..> Product : читает и сохраняет
    ProductRepository ..> PriceHistory : записывает
    Monitor --> ProductParser : получает цену
    Monitor --> ProductRepository : хранит результаты
```

## UML-диаграмма последовательности: автоматическая проверка

В отличие от команды проверки цены, эту задачу запускает само приложение. При обычном запуске интервал составляет 1800 секунд после завершения предыдущего обхода. Если с сайта не удалось получить корректные данные, предыдущая цена не заменяется нулём. Уведомление отправляется только при изменении стоимости.

```mermaid
sequenceDiagram
    actor U as Пользователь
    participant M as Monitor
    participant R as ProductRepository
    participant DB as PostgreSQL
    participant P as ProductParser
    participant S as Сайт
    participant T as Telegram Bot API
    loop Пока работает бот
        M->>R: get_tracked_products()
        R->>DB: SELECT товаров и telegram_id больше 0
        DB-->>R: Товары и владельцы
        R-->>M: Список для проверки
        loop Для каждого товара
            M->>P: get_product_info(url)
            P->>S: HTTP GET
            S-->>P: HTML страницы
            alt Ошибка получения данных
                P-->>M: Ошибка
                Note over M: Старая цена остаётся в БД
            else Данные получены и валюта совпадает
                P-->>M: ProductInfo
                M->>R: update_price(product_id, new_price)
                R->>DB: UPDATE времени проверки
                alt Цена изменилась
                    R->>DB: UPDATE цены и INSERT истории
                    R-->>M: Старая цена
                    M->>T: sendMessage со старой и новой ценой
                    T-->>U: Уведомление
                else Цена не изменилась или товар удалён
                    R-->>M: None
                    Note over M: Уведомление не отправляется
                end
            end
        end
        Note over M: asyncio.sleep(интервал)
    end
```

## Запуск

Нужны Docker и Docker Compose. В корне проекта скопировать пример настроек:

```bash
test -e .env || cp .env.example .env
```

В файле `.env` указать токен собственного бота, пароль БД и ключ для HTTP API. Если база уже создана, нужно использовать её действующий пароль. Интервал проверки задаётся параметром `CHECK_INTERVAL`.

```bash
docker compose build migrate
docker compose up -d --no-build
docker compose ps -a
```

Бот доступен в telegram, документация API — по адресу http://127.0.0.1:8000/docs. API работает с отдельным демонстрационным пользователем, чтобы не изменять товары реальных пользователей бота. Для запросов в Swagger нужен ключ из `.env`.

Остановка без удаления данных:

```bash
docker compose down
```

Для работы бота необходим доступ к Telegram Bot API и тестовому магазину.

## Документация и проверки

- [Анализ предметной области](docs/word/Анализ_предметной_области.docx)
- [Описание реализации и проверок](docs/word/Описание_реализации.docx)
- [Исходники диаграмм](docs/mmd/)
- [Добавление товара](docs/mmd/add_product_sequence.mmd)
- [Ручная проверка цены](docs/mmd/check_product_sequence.mmd)
- [Модель базы данных](docs/mmd/er.mmd)
- [Последовательность запроса к API](docs/mmd/api_sequence.mmd)

При изменениях в репозитории GitHub Actions запускает линтер, проверку типов, тесты, проверку орфографии и миграций. Локально пройдены 19 автоматических тестов. Подробности и результаты ручной проверки приведены в Word-документе.
