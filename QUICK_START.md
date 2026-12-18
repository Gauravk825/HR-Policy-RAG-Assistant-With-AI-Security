# ⚡ Quick Start - 5 Minute Setup

## Step 1: Get Your Free API Key (2 minutes)

1. Visit **https://console.groq.com**
2. Sign up (free, no credit card required)
3. Click "API Keys" → "Create API Key"
4. Copy your key (starts with `gsk_`)

## Step 2: Install (1 minute)

```bash
pip install -r requirements.txt
```

## Step 3: Configure (30 seconds)

Edit the `.env` file and replace this line:
```
GROQ_API_KEY=your-groq-api-key-here
```

With your actual key:
```
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

Save the file.

## Step 4: Ingest Documents (2 minutes)

```bash
python ingest.py
```

You'll see:
- ✓ Models downloading (first time only)
- ✓ Documents processing
- ✓ Embeddings generating
- ✓ Vector store building

## Step 5: Run the App (10 seconds)

```bash
streamlit run app.py
```

Browser opens automatically at `http://localhost:8501`

## Test It!

Try asking:
- "What is the maternity leave policy?"
- "How many days of annual leave?"
- "What is the notice period?"

---

## 🎯 Configuration Summary

Your `.env` file is configured for:

| Component | Service | Cost |
|-----------|---------|------|
| LLM | Groq (Llama 3.3 70B) | Free |
| Embeddings | HuggingFace | Free |
| Reranker | HuggingFace | Free |
| Vector DB | Qdrant (in-memory) | Free |
| Storage | Local filesystem | Free |

**Total cost: $0** ✨

---

## 🔧 Troubleshooting

**"Module not found"**
```bash
pip install -r requirements.txt --upgrade
```

**"API key invalid"**
- Check you copied the full key from Groq console
- Make sure you saved the `.env` file

**"Models downloading slowly"**
- First run downloads ~200MB of models
- This is normal, grab a coffee ☕

**"Cannot connect to Qdrant"**
- With `QDRANT_MODE=local` and `QDRANT_LOCATION=:memory:`, no connection needed
- Check your `.env` file has these values

---

## 📚 Next Steps

- **Read** `FREE_SETUP_GUIDE.md` for all configuration options
- **Try** different models and providers
- **Customize** the prompts in `hr_assistant/prompts.py`
- **Add** your own HR documents to `data/`

---

## 💡 Pro Tips

**Want persistent storage?**
Change in `.env`:
```env
QDRANT_LOCATION=./qdrant_storage
```

**Want 100% local (no internet)?**
Install Ollama and change in `.env`:
```env
LLM_PROVIDER=ollama
EMBEDDING_PROVIDER=ollama
```

**Want better quality?**
Use OpenAI (requires paid account):
```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your-key
```

---

**Need help?** Check `FREE_SETUP_GUIDE.md` for detailed documentation!

**Happy building! 🚀**
