# tg бот для мониторинга цен на товары

**Курсовая работа**  
Толмачев Василий, ИПС511-9
## Что хочу сделать

Хочу сделать tg бота, который будет сам следить за ценой товара. Пользователь отправляет ссылку из магазина, бот получает название и стоимость, а потом периодически проверяет её ещё раз. Если цена изменилась, приходит сообщение в telegram.

Например, человек добавил видеокарту за **45 000 ₽**, а спустя несколько дней цена стала **41 000 ₽**. Бот должен показать старую и новую цену, разницу **4 000 ₽** и ссылку на товар.

**Цель работы:** сделать бота, который сохраняет выбранные товары, проверяет цены и сообщает об изменениях.

**Для кого:** для людей, которые планируют покупку техники или других товаров и не хотят каждый день открывать сайты магазинов.

## Роли в системе

Сейчас в боте предусмотрена одна основная роль, **пользователь**. Он добавляет товары, следит за ценами и получает уведомления.

| Роль | Что может делать |
| --- | --- |
| Пользователь | Добавлять товары по ссылке, смотреть список, проверять цены, удалять товары и получать уведомления. |
| Администратор (возможное расширение) | В дальнейшем можно добавить отдельного админа, который будет смотреть ошибки парсинга, проверять состояние бота и управлять проблемными товарами. Пока эти функции не входят в первую версию. |

Отдельную роль администратора сейчас делать не планирую, потому что для основной задачи она не нужна. Сначала важно, чтобы нормально работало отслеживание цен для обычного пользователя.

## Что пользователь сможет делать

1. Запустить бота через `/start` и получить подсказку.
2. Отправить ссылку на товар и добавить его в отслеживание.
3. Посмотреть свои товары и последние цены.
4. Самостоятельно проверить цену товара.
5. Удалить товар из списка.
6. Посмотреть историю цены.
7. Получить сообщение, если цена изменилась.

Для **MVP** планирую поддержку **одного подходящего магазина**. Сначала проверю, что его страница отдаёт данные, которые можно прочитать через python. Поддержка других магазинов будет позже.

## Почему выбрал эти технологии

| Технология | Что делает в проекте |
| --- | --- |
| python | сам бот и логика работы с ценой |
| aiogram | получает сообщения и отправляет ответы через Telegram Bot API |
| Telegram Bot API | готовые методы telegram, через которые бот получает команды и отправляет сообщения |
| requests | отправляет HTTP-запрос на страницу товара и получает HTML |
| BeautifulSoup | ищет нужные поля в HTML, например название и цену |
| PostgreSQL | будет хранить пользователей, товары и историю проверок |
| SQLAlchemy | будет выполнять работу с PostgreSQL через модели python |
| APScheduler | будет запускать проверку цен по расписанию |
| pytest | проверяет функции без обращения к реальному магазину |
| Ruff | проверяет код и форматирование |
| mypy | проверяет указанные типы данных |
| CSpell | проверяет орфографию в коде и документации |
| GitHub Actions | запускает тесты и проверки при изменениях в репозитории |
| Docker Compose | позже позволит запускать приложение и базу вместе |

**Почему без своего API?** Telegram Bot API уже существует. Для первой версии отдельный веб-сервер и собственный REST API не нужны. aiogram обращается к Telegram Bot API с помощью long polling: периодически запрашивает новые сообщения через `getUpdates`.

**Почему requests и BeautifulSoup вместе?** requests получает исходный HTML, а BeautifulSoup разбирает его. Ни одна из этих библиотек не запускает JavaScript. Поэтому парсер не сможет работать с любым магазином без доработок.

**Как не заблокировать бота при запросе?** aiogram работает асинхронно, а requests ждёт ответ синхронно. В обработчике `/check` вызов парсера делается через `asyncio.to_thread`.


## Общая схема будущей работы

Здесь показан путь от ссылки пользователя до автоматической проверки и уведомления. **Это схема запланированной работы MVP.**

```mermaid
flowchart TD
    A["Пользователь отправляет ссылку"] --> B["aiogram принимает сообщение"]
    B --> C["Парсер получает название и цену"]
    C --> D{"Получилось получить данные?"}
    D -->|Нет| E["Бот сообщает об ошибке"]
    D -->|Да| F["Сохраняем товар и цену в PostgreSQL"]
    F --> G["APScheduler запускает повторную проверку"]
    G --> H["Парсер получает новую цену"]
    H --> I{"Цена изменилась?"}
    I -->|Да| J["Записываем цену и отправляем уведомление"]
    I -->|Нет| K["Ждём следующую проверку"]
    J --> K
    K --> G
```


## Схема архитектуры: кто с кем общается

На этой схеме видно, за что отвечает каждый компонент. Парсер общается с магазином по HTTP, а работа с PostgreSQL идёт через SQLAlchemy. **Компоненты базы и планировщика ещё предстоит написать.**

```mermaid
flowchart LR
    U["Пользователь"] <-->|"Сообщения"| TG["Telegram Bot API"]
    subgraph APP["Наше приложение на python"]
        H["aiogram: обработчики сообщений"]
        P["ProductParser: requests + BeautifulSoup"]
        R["ProductRepository: SQLAlchemy"]
        S["APScheduler: расписание"]
        C["PriceChecker: сравнение цен"]
        N["NotificationService: отправка сообщения"]
    end
    TG <-->|"getUpdates / sendMessage"| H
    H -->|"Проверить ссылку"| P
    H -->|"Сохранить товар"| R
    S -->|"Запустить проверку"| C
    C --> P
    C <--> R
    C -->|"Если цена изменилась"| N
    N --> TG
    P <-->|"HTTP GET / HTML"| SHOP["Страница интернет-магазина"]
    R <-->|"SQL"| DB[("PostgreSQL")]
```


## Что сможет делать пользователь (Use Case)

Это простая схема вариантов использования. Она показывает действия пользователя, а не внутреннюю работу программы.

```mermaid
flowchart LR
    U(["Пользователь"])
    subgraph BOT["tg бот для мониторинга цен"]
        A(["Добавить товар по ссылке"])
        B(["Посмотреть свои товары"])
        C(["Проверить цену вручную"])
        D(["Удалить товар"])
        E(["Посмотреть историю цен"])
        F(["Получить уведомление"])
    end
    U --- A
    U --- B
    U --- C
    U --- D
    U --- E
    F --> U
```


## uml классов

Здесь не все классы уже написаны. `ProductInfo` и `ProductParser` относятся к первой версии; классы для базы, расписания и уведомлений запланированы. Наследование не добавляю специально, пока для него нет причины.

```mermaid
classDiagram
    direction TB
    class User {
        +int id
        +int telegram_id
        +str username
    }
    class Product {
        +int id
        +int user_id
        +str name
        +str url
        +Decimal current_price
        +str currency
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
        +add_product(user_id, url, info)
        +get_products(user_id)
        +get_all_products()
        +save_checked_price(product_id, price)
    }
    class PriceChecker {
        +check_product(product_id)
        +check_all_products()
    }
    class NotificationService {
        +send_price_changed(telegram_id, product)
    }
    User "1" --> "0..*" Product : отслеживает
    Product "1" --> "0..*" PriceHistory : история
    ProductParser ..> ProductInfo : возвращает
    ProductRepository ..> Product : хранит
    ProductRepository ..> PriceHistory : записывает
    PriceChecker ..> ProductParser : получает цену
    PriceChecker ..> ProductRepository : читает и сохраняет
    PriceChecker ..> NotificationService : уведомляет
```



### Как читать связи на uml

- `User 1 → 0..* Product`: у одного пользователя может быть несколько отслеживаемых товаров.
- `Product 1 → 0..* PriceHistory`: у каждого товара будет несколько записей о цене.
- Пунктирная стрелка `..>` означает, что один класс использует другой, но не наследуется от него.
- `Decimal` нужен для хранения денег, чтобы не получать ошибки округления `float`.

`ProductInfo` будет обычным `dataclass`: в нём удобно хранить название, цену и валюту, не создавая вручную конструктор. У `ProductParser` два метода: `get_product_info()` получает данные по ссылке, а `extract_product_info()` разбирает уже полученный HTML. Благодаря такому разделению разбор HTML можно тестировать без интернета.


## Схема базы данных (ER)

В базе будет три основные таблицы. `PK` — первичный ключ, `FK` — внешний ключ, `UK` — уникальное поле. Пока это проект таблиц; подключение PostgreSQL будет следующим этапом.

```mermaid
erDiagram
    USERS ||--o{ PRODUCTS : отслеживает
    PRODUCTS ||--o{ PRICE_HISTORY : история
    USERS {
        int id PK
        bigint telegram_id UK
        string username
    }
    PRODUCTS {
        int id PK
        int user_id FK
        string name
        string url
        decimal current_price
        string currency
        datetime checked_at
    }
    PRICE_HISTORY {
        int id PK
        int product_id FK
        decimal price
        datetime checked_at
    }
```


## uml последовательности: команда /check

Это **первая реализуемая часть**. Пользователь отправляет команду с ссылкой, бот получает HTML и отвечает найденной ценой. На этом этапе товар ещё не сохраняется.

```mermaid
sequenceDiagram
    autonumber
    actor U as Пользователь
    participant T as Telegram Bot API
    participant A as aiogram
    participant P as ProductParser
    participant M as Сайт магазина
    U->>T: /check https://...
    A->>T: getUpdates (long polling)
    T-->>A: Сообщение с командой
    A->>P: get_product_info(url)
    Note over A,P: Вызов через asyncio.to_thread
    P->>M: HTTP GET (requests)
    M-->>P: HTML страницы
    Note over P: BeautifulSoup разбирает HTML
    alt Цена и валюта найдены
        P-->>A: ProductInfo
        A->>T: sendMessage с названием и ценой
        T-->>U: Ответ бота
    else Не удалось получить данные
        P-->>A: Ошибка
        A->>T: sendMessage с описанием проблемы
        T-->>U: Сообщение об ошибке
    end
```


## uml последовательности: добавление товара

Здесь показано, **как будет работать** `/add`, когда подключим PostgreSQL.

```mermaid
sequenceDiagram
    autonumber
    actor U as Пользователь
    participant T as Telegram Bot API
    participant A as Обработчик aiogram
    participant P as ProductParser
    participant M as Магазин
    participant R as ProductRepository
    participant DB as PostgreSQL
    U->>T: Отправляет ссылку на товар
    T-->>A: Сообщение через long polling
    A->>P: get_product_info(url)
    P->>M: HTTP GET через requests
    M-->>P: HTML страницы
    Note over P: BeautifulSoup извлекает данные
    alt Данные получены
        P-->>A: Название, цена, валюта
        A->>R: add_product(user_id, url, info)
        R->>DB: INSERT товара и первой цены
        DB-->>R: Успешно
        R-->>A: Товар добавлен
        A->>T: sendMessage: товар сохранён
        T-->>U: Подтверждение
    else Ошибка парсинга
        P-->>A: Не получилось получить цену
        A->>T: sendMessage: ошибка
        T-->>U: Сообщение
    end
```


## uml последовательности: автоматическая проверка

Это следующий этап. APScheduler запустит проверку, программа прочитает сохранённые товары, сравнит цены и при изменении отправит уведомление.

```mermaid
sequenceDiagram
    autonumber
    actor U as Пользователь
    participant S as APScheduler
    participant C as PriceChecker
    participant R as ProductRepository
    participant DB as PostgreSQL
    participant P as ProductParser
    participant M as Магазин
    participant N as NotificationService
    participant T as Telegram Bot API
    S->>C: check_all_products()
    C->>R: get_all_products()
    R->>DB: SELECT товаров
    DB-->>R: Сохранённые товары
    R-->>C: Список товаров
    loop Для каждого товара
        C->>P: get_product_info(url)
        P->>M: HTTP GET
        M-->>P: HTML
        P-->>C: Новая цена или ошибка
        alt Цена получена
            C->>R: save_checked_price(...)
            R->>DB: INSERT истории и UPDATE цены
            alt Цена изменилась
                C->>N: send_price_changed(...)
                N->>T: sendMessage(...)
                T-->>U: Уведомление
            else Цена не изменилась
                Note over C: Уведомление не отправляем
            end
        else Не удалось получить цену
            Note over C: Старую цену не заменяем нулём
        end
    end
```



## Какие проблемы могут возникнуть

- **Сайт поменял HTML.** Парсер может перестать находить цену, поэтому сначала тестирую один магазин и делаю проверку отсутствующих данных.
- **Цена загружается через JavaScript.** requests этого не увидит. Для MVP выбираю сайт, где нужные данные есть в HTML или в структурированных данных страницы.
- **Сайт недоступен.** Бот должен сообщить о проблеме, а при автоматической проверке не заменять старую цену нулём.
- **Цена без валюты.** Такую запись нельзя молча считать рублями, поэтому парсер должен вернуть ошибку.
- **Токен бота.** Он хранится в локальном `.env`, который не отправляется на GitHub.
- **Частые запросы.** Проверки нужно запускать с разумным интервалом, учитывать правила и ограничения выбранного сайта.

Исходники диаграмм также лежат в `docs/mmd/`. В README они отображаются прямо на GitHub, а отдельные файлы оставлены, чтобы было проще вносить изменения в схемы.
