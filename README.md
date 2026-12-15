# CYBER-FORGE

Local, sandboxed incident-response demo. The dashboard displays a multi-agent analysis, generated patch verification, human approval gate, and an exportable incident report.

## Run

```powershell
python -m pip install -r requirements.txt
ollama pull llama3.2:3b
streamlit run ui/app.py
```

Use **Live engine** for the local Ollama workflow. **Demo mode** is a fast fallback for presenting without model inference.

Containment controls are simulated and do not modify a real network, firewall, or account.
