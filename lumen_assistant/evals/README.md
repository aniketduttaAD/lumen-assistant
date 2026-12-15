# Lumen Chat offline evals (scaffold)

Score **recorded** chat transcripts against golden expectations without calling a
live LLM.

## Run

```bash
python lumen_assistant/evals/run.py \
  --fixture lumen_assistant/evals/fixtures/howto_search_app_knowledge.json \
  --transcript lumen_assistant/evals/examples/howto_search_app_knowledge.pass.json
```
