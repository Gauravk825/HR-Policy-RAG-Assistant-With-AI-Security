# 🆓 Free Setup Guide - No Google Cloud Required!

This guide shows you how to run the HR Policy RAG Assistant using **100% free services** - no cloud accounts, no credit cards needed (except for Groq API which is free).

## 🚀 Quick Start (5 minutes)

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 2. Get Your Free Groq API Key

1. Go to [https://console.groq.com](https://console.groq.com)
2. Sign up (free, no credit card)
3. Create an API key
4. Copy the key

### 3. Configure Your Environment

```bash
# Copy the free configuration template
cp .env.free .env

# Edit .env and paste your Groq API key
# Replace: GROQ_API_KEY=your-groq-api-key-here
# With: GROQ_API_KEY=gsk_xxxxxxxxxxxxx
```

### 4. Run the Application

```bash
# Ingest documents (first time only, ~2-3 minutes)
python ingest.py

# Start the chat interface
streamlit run app.py
```

That's it! 🎉

---

## 📋 What You Get (All Free)

| Component | Free Solution | Cost |
|-----------|---------------|------|
| **LLM** | Groq (Llama 3.3 70B) | $0 |
| **Embeddings** | HuggingFace sentence-transformers | $0 |
| **Reranker** | HuggingFace cross-encoder | $0 |
| **Vector Store** | Qdrant (in-memory or local) | $0 |
| **Storage** | Local filesystem | $0 |
| **Total** | | **$0** |

---

## 🎯 Configuration Options

### Option 1: Minimal Setup (Recommended)

**Best for:** Quick testing, learning, development

```env
# .env
STORAGE_MODE=local
LLM_PROVIDER=groq
GROQ_API_KEY=your-key-here
EMBEDDING_PROVIDER=local
RERANKER_PROVIDER=local
QDRANT_MODE=local
QDRANT_LOCATION=:memory:
```

✅ **Pros:**
- Zero cost
- Fast setup (5 minutes)
- No cloud accounts needed
- Good performance

⚠️ **Cons:**
- Data lost on restart (in-memory Qdrant)
- Requires re-ingestion each time

### Option 2: Persistent Storage

**Best for:** Development, repeated use

```env
# .env
STORAGE_MODE=local
LLM_PROVIDER=groq
GROQ_API_KEY=your-key-here
EMBEDDING_PROVIDER=local
RERANKER_PROVIDER=local
QDRANT_MODE=local
QDRANT_LOCATION=./qdrant_storage  # Data persists on disk
```

✅ **Pros:**
- Zero cost
- Data persists between restarts
- No re-ingestion needed

### Option 3: Fully Local (No Internet After Setup)

**Best for:** Privacy, offline use

```env
# .env
STORAGE_MODE=local
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
LLM_MODEL_NAME=llama3
EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL_NAME=nomic-embed-text
RERANKER_PROVIDER=local
QDRANT_MODE=local
QDRANT_LOCATION=./qdrant_storage
```

**Additional setup for Ollama:**
```bash
# Install Ollama from https://ollama.com
# Then pull the models:
ollama pull llama3
ollama pull nomic-embed-text
```

✅ **Pros:**
- 100% private
- Works offline
- Zero cost
- No API keys needed

⚠️ **Cons:**
- Requires ~8GB RAM
- Slower than Groq
- Initial model download (~4GB)

---

## 🔧 Alternative Free Services

### LLM Providers

| Provider | Free Tier | Speed | Quality | Setup |
|----------|-----------|-------|---------|-------|
| **Groq** ⭐ | Generous | ⚡⚡⚡ Very Fast | Excellent | Easy |
| **Ollama** | Unlimited | ⚡ Moderate | Good | Medium |
| **OpenAI** | $5 credit | ⚡⚡ Fast | Excellent | Easy |
| **Google AI** | Free | ⚡⚡ Fast | Excellent | Easy |

**Groq** is recommended for the best free experience.

### To use OpenAI instead:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your-openai-key
LLM_MODEL_NAME=gpt-3.5-turbo
```

### To use Google AI (free Gemini):

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your-google-ai-key
LLM_MODEL_NAME=gemini-1.5-flash
```

### Embedding Providers

| Provider | Free Tier | Quality | Setup |
|----------|-----------|---------|-------|
| **Local (HF)** ⭐ | Unlimited | Good | Auto |
| **Ollama** | Unlimited | Good | Medium |
| **OpenAI** | Small | Excellent | Easy |

**Local HuggingFace** is recommended - downloads automatically on first run (~90MB).

### Vector Store Options

| Option | Persistence | Cost | Performance |
|--------|-------------|------|-------------|
| **In-memory** ⭐ | No | $0 | Fastest |
| **Local disk** | Yes | $0 | Fast |
| **Qdrant Cloud** | Yes | $0 (1GB) | Fast |

---

## 📦 First Run Details

When you run `python ingest.py` for the first time:

1. **Downloads models** (~2-3 minutes):
   - Sentence transformer: ~90MB
   - Cross-encoder: ~80MB
   
2. **Processes documents** (~1 minute):
   - Reads 10 HR policy files
   - Chunks text
   - Generates embeddings
   
3. **Stores in Qdrant** (~30 seconds):
   - Creates collections
   - Indexes vectors

**Total time:** ~3-5 minutes

**Disk space needed:**
- Models: ~200MB
- Processed data: ~5MB
- Qdrant storage (if persistent): ~10MB

---

## 🎮 Testing Your Setup

After setup, try these test questions:

```
1. "What is the maternity leave policy?"
2. "How many days of annual leave do I get?"
3. "What is the notice period?"
4. "Can I work from home?"
```

---

## 🐛 Troubleshooting

### "Module not found" error
```bash
pip install -r requirements.txt --upgrade
```

### Groq API rate limit
Free tier limits:
- 30 requests/minute
- 14,400 requests/day

For testing, this is plenty. If you hit limits, wait a minute or switch to Ollama.

### Models downloading slowly
HuggingFace models auto-download on first use. Progress shows in terminal. Patience! ☕

### Qdrant connection error (in-memory mode)
```env
# Make sure you have:
QDRANT_MODE=local
QDRANT_LOCATION=:memory:
```

### Out of memory error
Reduce batch sizes or use lighter models:
```env
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2  # Smaller
```

---

## 💡 Performance Tips

### Speed Up Inference
1. Use Groq (fastest)
2. Reduce `TOP_K_RESULTS` in config.py
3. Set `RERANKER_PROVIDER=none` (faster but less accurate)

### Reduce Memory Usage
1. Use lighter embedding models
2. Use in-memory Qdrant
3. Reduce batch sizes

### Improve Quality
1. Keep reranker enabled
2. Increase `RERANK_CANDIDATE_K`
3. Use better embeddings (OpenAI)

---

## 🚀 Upgrading to Cloud (Optional)

When ready to deploy, you can upgrade individual components:

```env
# Keep free local components, upgrade just LLM
LLM_PROVIDER=openai  # Better quality
EMBEDDING_PROVIDER=local  # Still free
RERANKER_PROVIDER=local  # Still free

# Or upgrade vector store for sharing
QDRANT_MODE=cloud
QDRANT_URL=https://your-cluster.qdrant.io
```

Mix and match! You don't need to upgrade everything at once.

---

## 📚 Additional Resources

- **Groq Console:** https://console.groq.com
- **Ollama:** https://ollama.com
- **HuggingFace Models:** https://huggingface.co/models
- **Qdrant Docs:** https://qdrant.tech/documentation

---

## ✅ Checklist

- [ ] Python 3.9+ installed
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] Free Groq API key obtained
- [ ] `.env` file created and configured
- [ ] Ingestion completed (`python ingest.py`)
- [ ] App running (`streamlit run app.py`)
- [ ] Test questions working

---

**Need help?** Check the troubleshooting section or open an issue on GitHub.

**Happy coding! 🎉**
