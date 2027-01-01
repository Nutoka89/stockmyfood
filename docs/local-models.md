<p align="right"><a href="../README.md">Start page</a> · <b>English</b> · <a href="local-models.de.md">Deutsch</a></p>

# Which model for the AI at home?

As of December 2026. New models appear every few weeks, so take this as a starting point.

**In short:** Use [Ollama](https://ollama.com) and a model that can see pictures. Try `qwen3-vl:4b` with 8 GB of graphics memory and `qwen3-vl:8b` with 12 GB. Without a graphics card, take a small model and some patience.

## Tested with StockMyFood

| Model | Computer | Result |
| --- | --- | --- |
| Gemma 3 4B in Ollama | 4 processor cores, no graphics card | About a minute per photo. Name and brand were right, the size was wrong at times. |

This is the only model tried with the app so far. The programs LM Studio, llama.cpp and vLLM have not been tried with it either.

## Suggested, not tested

These suggestions follow from the sizes and abilities given in the Ollama library, not from trying them with this app.

| Graphics memory | Model | Download |
| --- | --- | --- |
| none, or 6 GB | [`qwen3-vl:2b`](https://ollama.com/library/qwen3-vl) | 1.9 GB |
| 8 GB | [`qwen3-vl:4b`](https://ollama.com/library/qwen3-vl) | 3.3 GB |
| 12 GB | [`qwen3-vl:8b`](https://ollama.com/library/qwen3-vl) or [`gemma4:e4b`](https://ollama.com/library/gemma4) | 6.2 GB, 6.6 to 9.5 GB |
| 24 GB | [`gemma4:26b`](https://ollama.com/library/gemma4) | 16 to 19 GB |

`qwen3-vl` needs Ollama 0.12.7 or newer. According to its makers it reads text in 32 languages, which should help with packages.

## Choosing one

- **Pictures:** Without them the AI cannot recognise photos. With Ollama, the app marks models that cannot see pictures in the list.
- **Memory:** The model has to fit into the memory of the graphics card, with 1 to 2 GB to spare. Otherwise the processor does part of the work, and that is much slower. On a Mac with an Apple chip, graphics and programs share the memory.
- **No graphics card:** It works, but expect minutes for recipes and for going through the whole stock. The app waits up to ten minutes for an answer.
- **Names ending in `cloud`:** These run at Ollama, not at home. Your photos would leave your network.

## Trying it

1. Get the model: `ollama pull qwen3-vl:4b`
2. In the app, open "More", "Management and settings", "AI and services", "AI account", "A model of your own", and choose it.
3. Photograph three or four packages you know. Are name, brand and size right? If not, try the next larger model.

Look over what a small model suggests before you save it. If it is too slow or too often wrong, an [AI service](guide.md#ai) with a key of your own is the easier way.
