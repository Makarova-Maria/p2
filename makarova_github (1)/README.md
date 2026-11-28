# RAG по регламентам (практическая №2, вариант 3)

Документы PDF/DOCX → MinIO → чанки → эмбеддинги → pgvector → гибридный поиск → ответ LLM.
Все документы в `data/docs` вымышленные, учебные.

## Запуск

Нужен Docker Desktop. Ориентир: 8 ГБ оперативной памяти и около 10 ГБ свободного диска.
Команды выполняются в папке проекта.

```bash
docker compose --profile llm up -d --build      # первый раз долго: скачиваются образы и модель
docker compose logs -f ingest                   # ждать строку "Готово: ... ошибок 0", выход Ctrl+C
docker compose exec ollama ollama pull qwen2.5:1.5b
```

Слабый компьютер: запустить без LLM — `docker compose up -d --build`
(поиск работает, вместо ответа показываются найденные фрагменты).

| Что | Адрес |
|---|---|
| Форма вопроса | http://localhost:8000 |
| Swagger (все запросы) | http://localhost:8000/docs |
| Консоль MinIO (minioadmin / minioadmin) | http://localhost:9001 |

Пароли демонстрационные, порты открыты только на этом компьютере.

## Проверка

```bash
docker compose run --rm --no-deps api python evaluate.py
docker compose exec postgres psql -U rag -d rag -c "SELECT file_name, chunk_count FROM documents;"
docker compose --profile llm ps -a
docker ps
```

## Добавить свой документ

Положить PDF или DOCX в `data/docs` и выполнить `docker compose run --rm ingest`.

## Остановка

```bash
docker compose --profile llm down       # данные сохраняются
docker compose --profile llm down -v    # удалить и данные
```

## Если что-то не работает

| Симптом | Что сделать |
|---|---|
| `Cannot connect to the Docker daemon` | открыть Docker Desktop и дождаться запуска |
| не скачивается образ | проверить интернет, повторить `docker compose pull` |
| `port is already allocated` | в `docker-compose.yml` изменить левый порт, например `127.0.0.1:8001:8000` |
| `ingest` завершился с ошибкой | `docker compose logs ingest`; модель эмбеддингов качается с Hugging Face, нужен интернет |
| изменён `sql/init.sql` | `docker compose down -v`, затем запустить заново |
| изменён код в `app/` | повторить запуск с `--build` |
| ответ LLM очень долгий или контейнер падает | увеличить память Docker или запустить без LLM |
