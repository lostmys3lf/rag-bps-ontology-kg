# RAG with Semantic Similarity and Ontology Knowledge Graph (BPS Case Study)

Repo ini berisi dua sistem Question Answering berbasis **Retrieval-Augmented Generation (RAG)** untuk data statistik Indonesia (BPS):

1. **Semantic Similarity RAG** — retrieval pakai embedding (IndoBERT) + FAISS.
2. **Ontology / Knowledge Graph RAG** — retrieval pakai Knowledge Graph (Neo4j) + LLM. :contentReference[oaicite:0]{index=0}

Keduanya diimplementasikan sebagai backend FastAPI dengan antarmuka web sederhana.

---

## 1. Fitur Utama

- **Semantic Similarity RAG**
  - Embedding teks menggunakan model `indobenchmark/indobert-base-p1`.
  - Index vektor menggunakan **FAISS** untuk pencarian cepat.
  - Backend **FastAPI** dengan endpoint utama `/query`.
  - Mengembalikan jawaban + daftar sumber (nama file CSV BPS). :contentReference[oaicite:1]{index=1}  

- **Ontology / Knowledge Graph RAG**
  - Data BPS diubah menjadi node & relasi dalam **Knowledge Graph** (Neo4j/RDF).
  - Query natural language → ekstraksi entitas → query Cypher ke Neo4j → konteks untuk LLM.
  - Mendukung query relasional dan multi-hop (misal perbandingan antar provinsi dan tahun). :contentReference[oaicite:2]{index=2}  

---

## 2. Struktur Project (ringkas)

Struktur di repo ini (kurang lebih):

```text
.
├─ backend/            # Semantic Similarity RAG (FastAPI + FAISS)
├─ kg_rag/             # Ontology / Knowledge Graph RAG
├─ augmentationData.ipynb
├─ KG_RAG_FIX_COMPLETION_REPORT.md
├─ START_KG_RAG_SERVER.bat
├─ start_server.py     # helper / entrypoint semantic RAG (opsional)
├─ start_server.bat    # script jalanin server (opsional)
├─ test_api.py         # script uji API
├─ test_working_server.py
├─ .gitignore
└─ README.md
