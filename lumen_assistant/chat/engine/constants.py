# Lumen Assistant - AI Assistant integration for Frappe Framework
# Copyright (C) 2025-2026 Aniket Dutta
# AGPL-3.0 License

"""Every fixed value the chat engine uses. Changing one is a code change with a test.

Model ids, limits and prices were read from Google's model and pricing pages on 2026-12-11
(paid tier, standard inference, USD per 1M tokens).
"""

MODELS = {
    "gemini-4-carbon": {
        "label": "Gemini 4 Carbon",
        "tier": "deep",
        "context_window": 1_048_576,
        "max_output": 65_536,
        "thinking_levels": ("low", "medium", "high"),
        "vision": True,
        "price_input": 4.00,
        "price_cached": 0.20,
        "price_output": 20.00,
        "fallback": "gemini-4-neon",
    },
    "gemini-4-neon": {
        "label": "Gemini 4 Neon",
        "tier": "deep",
        "context_window": 1_048_576,
        "max_output": 65_536,
        "thinking_levels": ("low", "medium", "high"),
        "vision": True,
        "price_input": 3.00,
        "price_cached": 0.15,
        "price_output": 15.00,
        "fallback": "gemini-4-hydrogen",
    },
    "gemini-4-hydrogen": {
        "label": "Gemini 4 Hydrogen",
        "tier": "work",
        "context_window": 1_048_576,
        "max_output": 65_536,
        "thinking_levels": ("low", "medium", "high"),
        "vision": True,
        "price_input": 1.50,
        "price_cached": 0.075,
        "price_output": 7.50,
        "fallback": "gemini-3.5-flash-lite",
    },
    "gemini-3.5-flash-lite": {
        "label": "Gemini 3.5 Flash-Lite",
        "tier": "fast",
        "context_window": 1_048_576,
        "max_output": 65_536,
        "thinking_levels": ("minimal", "low", "medium", "high"),
        "vision": True,
        "price_input": 0.30,
        "price_cached": 0.03,
        "price_output": 2.50,
        "fallback": None,
    },
}

DEFAULT_MODEL = "gemini-4-hydrogen"
FAST_MODEL = "gemini-3.5-flash-lite"
AUTO = "auto"

MAX_TOOL_ITERATIONS = 6
TURN_TIMEOUT_SECONDS = 300
PROVIDER_TIMEOUT_SECONDS = 60
BREAKER_FAILURES = 3
BREAKER_OPEN_SECONDS = 60
USER_REQUESTS_PER_MINUTE = 20
ALERT_AT_PERCENT = 80
INTERRUPT_TTL_SECONDS = 3_600

# Estimation used only to decide what fits; recorded numbers always come from Gemini.
CHARS_PER_TOKEN = 4
TOKENS_PER_IMAGE = 1_100
TOKENS_PER_PDF_PAGE = 560

# Tools every turn starts with when tools load as needed (plus find_tools / load_skill / save_memory).
# Light set for FAST / short turns; work set for WORK / DEEP and explicit work tier.
CORE_TOOLS_LIGHT = (
    "search_documents",
    "get_document",
    "get_doctype_info",
)
CORE_TOOLS_LIGHT_HOWTO = (
    "search_app_knowledge",
    "get_doctype_logic",
    "list_installed_apps",
    "get_app_overview",
)
CORE_TOOLS_LIGHT_REPORT = (
    "report_list",
    "report_requirements",
    "generate_report",
)
CORE_TOOLS_HOWTO = (
    "search_app_knowledge",
    "get_doctype_logic",
    "get_doctype_info",
    "list_installed_apps",
    "get_app_overview",
)
CORE_TOOLS_REPORT = (
    "report_list",
    "report_requirements",
    "generate_report",
    "list_documents",
)
CORE_TOOLS_DATA = (
    "list_documents",
    "search_documents",
    "get_document",
    "get_doctype_info",
)
CORE_TOOLS_LEAN = (
    "search_documents",
    "get_document",
    "list_documents",
    "get_doctype_info",
    "report_list",
)
CORE_TOOLS_WORK = (
    "get_document",
    "list_documents",
    "search_documents",
    "get_doctype_info",
    "get_doctype_logic",
    "search_app_knowledge",
    "report_list",
    "report_requirements",
    "generate_report",
)
# Most tool definitions one call starts with, even with load-as-needed switched off. Every
# definition is billed on every call; find_tools reaches the rest.
MAX_INITIAL_TOOLS = 40

# Back-compat alias: callers that still reference CORE_TOOLS get the full work set.
CORE_TOOLS = CORE_TOOLS_WORK

# Skills index budget in the system prompt (~chars; estimate tokens as chars/4).
SKILLS_INDEX_MAX_CHARS = 6_000
SKILLS_INDEX_FAST_MAX_CHARS = 1_200
# Hard cap on skill body returned by load_skill (chat engine only; MCP resources are unchanged).
LOAD_SKILL_MAX_CHARS = 16_000
STICKY_STEPDOWN_FAST_TURNS = 2

INDEX_MAX_FILE_BYTES = 256 * 1024
INDEX_EXCLUDES = (
    "node_modules",
    "dist",
    ".git",
    "__pycache__",
    "translations",
    "locale",
    "sites",
    ".env",
)
INDEX_EXCLUDE_SUFFIXES = (".min.js", ".map", ".bundle.js")
KNOWLEDGE_SECONDARY_APPS = ("frappe", "erpnext", "lumen_assistant")
SOURCE_EXTENSIONS = (".py", ".js", ".html", ".jinja", ".json", ".md", ".css", ".vue")

# Lumen Chat Usage Log.purpose values.
PURPOSES = ("turn", "compaction", "suggestion", "summary")
