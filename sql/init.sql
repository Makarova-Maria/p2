CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE documents (
    doc_id      SERIAL PRIMARY KEY,
    file_name   TEXT NOT NULL UNIQUE,
    file_hash   TEXT NOT NULL,
    chunk_count INT  NOT NULL,
    loaded_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE chunks (
    chunk_id  BIGSERIAL PRIMARY KEY,
    doc_id    INT  NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    chunk_no  INT  NOT NULL,
    section   TEXT NOT NULL DEFAULT '',
    content   TEXT NOT NULL,
    embedding vector(384) NOT NULL,
    tsv       tsvector GENERATED ALWAYS AS
              (to_tsvector('russian', section || ' ' || content)) STORED,
    UNIQUE (doc_id, chunk_no)
);

-- Векторный индекс: приближённый поиск ближайших соседей по косинусному расстоянию
CREATE INDEX chunks_embedding_hnsw ON chunks
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- Полнотекстовый индекс
CREATE INDEX chunks_tsv_gin ON chunks USING gin (tsv);
