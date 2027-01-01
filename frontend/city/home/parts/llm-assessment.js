// The LLM node's written assessment (R-LLM-01, CL-044): fixed here, never read from a feed or the server. Every fact
// carries the address of the page it was checked on; the notes about Khadijah herself are about this project's own code,
// so they have no web page. Checked 2026-11-03 on the makers' and projects' own pages; update by hand when it is revisited.
// The "Check for new items" button (cards.js, services/llm_watch.py) never changes anything in this file.

const LLM_DEEP_FREEZE = o => {
    Object.values(o).forEach(v => {
        if (v && typeof v === 'object') LLM_DEEP_FREEZE(v);
    });
    return Object.freeze(o);
};

const LLM_CHECKED_NOTE = 'Facts checked on the makers’ own pages on 2026-11-03. Sizes are Ollama download sizes; file size is not peak memory.';

const LLM_BOTTOM_LINE =
    'Worth adding as a side option for ordinary chat (privacy, offline, cost), starting with Qwen3.5 9B. Not a replacement for Claude on anything that needs real reliability, and it cannot touch IBKR at all.';

const LLM_ASSESSMENT = LLM_DEEP_FREEZE([
    {
        id: 'about_khadijah',
        title: 'What this actually means for Khadijah',
        items: [
            { text: 'No home automation exists in Khadijah today — "offline autonomy" would only mean the chat/reasoning step keeps working, not lights or smart-home control.' },
            { text: 'Still cloud: the reasoning calls to Haiku, Sonnet, Opus, Gemini and any other AI you switch to. Your speech is turned into words on this laptop.' },
            { text: 'The IBKR connector is a Claude-only feature — a local model can never reach it, whatever else gets built.' },
            { text: 'Token cost is not a live problem at this scale; the Claude Usage card shows the real spend.' }
        ]
    },
    {
        id: 'models',
        title: 'Models that fit your hardware (ROG G16, RTX 5070 Ti, 12GB VRAM)',
        items: [
            {
                text: 'Qwen3.5 9B — 6.6 to 7.6 GB, 256K window, text and image, tagged tools and thinking. The suggested default.',
                url: 'https://ollama.com/library/qwen3.5'
            },
            {
                text: 'Gemma 4 12B — 7.7 to 8.0 GB, 256K window, text and image, native function calling. The weights fit, but a long window needs more memory than the file size shows.',
                url: 'https://ollama.com/library/gemma4'
            },
            {
                text: 'Gemma 4 E4B — 6.6 to 9.5 GB, 128K window, text and image. A lighter Gemma 4.',
                url: 'https://ollama.com/library/gemma4'
            },
            {
                text: 'DeepSeek-R1 8B — 5.2 GB, 128K window, weights under the MIT License. A distilled model that shows its reasoning.',
                url: 'https://ollama.com/library/deepseek-r1'
            },
            {
                text: 'Qwen3.5 4B — 3.3 to 4.0 GB, 256K window. The safe fit if the 9B runs tight.',
                url: 'https://ollama.com/library/qwen3.5'
            },
            {
                text: 'Gemma 3 4B — 3.4 GB, 128K window, text and image. An older small option.',
                url: 'https://ollama.com/library/gemma3'
            },
            {
                text: 'Phi-4-mini — 3.8B, 2.5 GB, 128K window, tools. An older small option.',
                url: 'https://ollama.com/library/phi4-mini'
            },
            {
                text: 'A Q4_K_M file runs about 4.0 GB per 7B model (the author’s estimate).',
                url: 'https://blog.starmorph.com/blog/local-llm-inference-tools-guide'
            }
        ]
    },
    {
        id: 'tool_calling',
        title: 'Tool-calling (if Khadijah ever had it call local functions)',
        items: [
            { text: 'Qwen3.5 is tagged for tools and thinking.', url: 'https://ollama.com/library/qwen3.5' },
            { text: 'Gemma 4 lists native function-calling support.', url: 'https://ollama.com/library/gemma4' },
            { text: 'Phi-4-mini is tagged for tools.', url: 'https://ollama.com/library/phi4-mini' },
            {
                text: 'No trustworthy benchmark was found for these models, so no percentages are given. Self-reported scores can be unverified: test a model on Khadijah’s own tasks before trusting it.',
                url: 'https://daily.dev/blog/where-to-follow-open-weight-local-llm-news/'
            }
        ]
    },
    {
        id: 'precedent',
        title: 'A real precedent',
        items: [
            {
                text: 'OpenJarvis (Stanford Hazy Research) is an open-source, local-first agent framework with built-in Ollama support; its presets include a morning briefing, a research agent and a local coding agent.',
                url: 'https://registry.ollama.ai/blog/openjarvis'
            },
            {
                text: 'Its GitHub page lists a native Windows installer and a desktop installer (Ollama’s post says WSL2 or the desktop app), and its newest releases are development builds.',
                url: 'https://github.com/open-jarvis/OpenJarvis'
            }
        ]
    },
    {
        id: 'safety',
        title: 'Safety',
        items: [
            {
                text: 'The MCP servers repository says its reference servers are educational examples, not production-ready, and tells developers to add safeguards for their own threat model.',
                url: 'https://github.com/modelcontextprotocol/servers'
            },
            {
                text: 'So for a local agent: no automatic tool approval, a confirmation before any shell command, or run it in a container.',
                url: 'https://github.com/modelcontextprotocol/servers'
            },
            {
                text: 'Ollama’s post on running AI agents safely inside Fly.io’s cloud computers (Ollama’s cloud models, not local ones), 2026-10-13.',
                url: 'https://ollama.com/blog/fly-io-sprites'
            }
        ]
    },
    {
        id: 'traps',
        title: 'Four traps when reading any model claim',
        items: [
            { text: 'Self-reported benchmarks may be unverified.', url: 'https://daily.dev/blog/where-to-follow-open-weight-local-llm-news/' },
            { text: 'Open-weight does not mean an unrestricted license: read the model card.', url: 'https://daily.dev/blog/where-to-follow-open-weight-local-llm-news/' },
            { text: 'File size is not peak memory: the working memory (the KV cache) comes on top.', url: 'https://daily.dev/blog/where-to-follow-open-weight-local-llm-news/' },
            { text: 'Support in llama.cpp does not mean Ollama or LM Studio support it yet.', url: 'https://daily.dev/blog/where-to-follow-open-weight-local-llm-news/' }
        ]
    },
    {
        id: 'keep_up',
        title: 'Where to keep up (the button below reads all but the ones marked)',
        items: [
            { text: 'r/LocalLLaMA — community benchmarks and hardware reports.', url: 'https://www.reddit.com/r/LocalLLaMA/' },
            { text: 'Hugging Face trending — what people are downloading now; check the model card for license and format (no feed, so not in the button).', url: 'https://huggingface.co/models?sort=trending' },
            { text: 'Hugging Face blog.', url: 'https://huggingface.co/blog' },
            { text: 'Ollama blog and releases — which models and features the runtime supports.', url: 'https://ollama.com/blog' },
            { text: 'llama.cpp releases — whether a new model really runs locally.', url: 'https://github.com/ggml-org/llama.cpp/releases' },
            { text: 'Mistral news.', url: 'https://mistral.ai/news' },
            { text: 'OpenJarvis releases.', url: 'https://github.com/open-jarvis/OpenJarvis/releases' },
            { text: 'Interconnects (Nathan Lambert) — weekly analysis of open and closed models.', url: 'https://www.interconnects.ai/' },
            { text: 'LM Studio blog — desktop app compatibility (no feed, so not in the button).', url: 'https://lmstudio.ai/blog' },
            { text: 'Unsloth blog — fine-tuning and memory-saving notes (no feed, so not in the button).', url: 'https://unsloth.ai/blog' },
            { text: 'daily.dev’s guide to following open-weight news (a guide, not in the button).', url: 'https://daily.dev/blog/where-to-follow-open-weight-local-llm-news/' },
            { text: 'StarMorph’s guide to local inference tools and quantization (a guide, not in the button).', url: 'https://blog.starmorph.com/blog/local-llm-inference-tools-guide' },
            { text: 'Awesome Local LLM — a directory of engines, UIs, models and MCP servers, not a news feed (not in the button).', url: 'https://github.com/rafska/Awesome-local-LLM' }
        ]
    }
]);
