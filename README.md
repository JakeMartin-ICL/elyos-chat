# Elyos chat

A small command-line chat app that streams responses from an LLM and can call two tools: a fast weather lookup and a slow research endpoint. Built for the Elyos take-home.

## Setup

Requires Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` with your keys:

```
ELYOS_API_KEY=your_elyos_key
OPENAI_API_KEY=your_openai_key
```

## Run

```bash
python main.py
```

## Using it

Type a message at the `>` prompt and the reply streams back as it arrives. Weather and research questions trigger the matching tool automatically, with a spinner during the slow research calls. While a turn is running, Ctrl+C cancels it and drops you back to the prompt. Type `quit`, `exit`, or `q` to leave.

## Layout

- `api.py` — the weather and research client, including timeout, rate-limit, and error handling.
- `main.py` — the chat loop: streaming, tool calling, conversation history, and cancellation.
- `DISCOVERY.md` — the undocumented API behaviours found while building this, and how each is handled.

The model is set by `MODEL` in `main.py`.