#!/usr/bin/env python3
"""Machine-translate the 卫月 main repo's plugin descriptions into Simplified Chinese.

Reads the main repo's pluginmaster.json and translations.json, translates only entries that are
new or whose original text changed, and writes translations.json back. Uses GitHub Models with
the workflow's GITHUB_TOKEN (permission `models: read`). Stops early when the free quota runs
out; the next run continues where this one stopped.

translations.json:
  { "<InternalName>": { "Punchline":   { "Original": "...", "Translated": "..." },
                        "Description": { "Original": "...", "Translated": "..." } } }
A field is present only when it has been translated. Text that already contains Chinese is skipped.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

SOURCE_URL = "https://raw.githubusercontent.com/Dalamud-DailyRoutines/PluginDistD17/main/pluginmaster.json"
OUTPUT = "translations.json"
ENDPOINT = "https://models.github.ai/inference/chat/completions"
CATALOG = "https://models.github.ai/catalog/models"
# First one available in the catalog is used. Override with env MODEL.
MODEL_CANDIDATES = ["openai/gpt-4.1-mini", "openai/gpt-4o-mini", "openai/gpt-4.1", "openai/gpt-4o"]

BATCH_CHARS = 2500          # source characters per request; keeps us inside the free per-request token limits
MAX_REQUESTS = int(os.environ.get("MAX_REQUESTS", "100"))
REQUEST_INTERVAL = 5.0      # seconds between requests (free tier allows ~10-15 per minute)
FIELDS = ("Punchline", "Description")
CJK = re.compile(r"[\u4e00-\u9fff]")

SYSTEM_PROMPT = """你是《最终幻想14》（FFXIV）国服玩家社区的译者，负责把 Dalamud 插件的简介翻译成简体中文。
要求：
- 准确、自然、简洁，符合中文玩家的说法；游戏内名词使用国服官方译名（如 Duty Finder=任务搜索器，Retainer=雇员，Glamour=幻化，Hotbar=热键栏）。
- 不翻译：插件名、命令（以 / 开头）、URL、代码、按键名、作者名、版本号。
- 保留原文的换行和 Markdown 格式。
- 不添加原文没有的内容，不加解释。
输入是一个 JSON 对象，键是编号，值是英文原文。输出一个 JSON 对象，键保持不变，值是对应的中文译文。只输出 JSON。"""


def log(msg):
    print(msg, flush=True)


def http_json(url, token=None, body=None, timeout=120):
    headers = {"Accept": "application/json", "User-Agent": "FFXIVDalamudPlugins-translate"}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8-sig"))


def normalize(text):
    return (text or "").replace("\r\n", "\n").strip()


def pick_model(token):
    forced = os.environ.get("MODEL")
    if forced:
        return forced
    try:
        ids = {m.get("id") for m in http_json(CATALOG, token)}
        for model in MODEL_CANDIDATES:
            if model in ids:
                return model
        log(f"::warning::none of {MODEL_CANDIDATES} in catalog; available: {sorted(i for i in ids if i)}")
    except Exception as e:
        log(f"::warning::could not read model catalog: {e}")
    return MODEL_CANDIDATES[0]


def collect_work(plugins, translations):
    """Returns [(InternalName, field, text)] that need (re)translation."""
    work = []
    for p in plugins:
        name = p.get("InternalName")
        if not name:
            continue
        entry = translations.get(name, {})
        for field in FIELDS:
            text = normalize(p.get(field))
            if not text or CJK.search(text):
                continue
            old = entry.get(field)
            if old and old.get("Original") == text and old.get("Translated"):
                continue
            work.append((name, field, text))
    return work


def batches(work):
    batch, size = [], 0
    for item in work:
        if batch and size + len(item[2]) > BATCH_CHARS:
            yield batch
            batch, size = [], 0
        batch.append(item)
        size += len(item[2])
    if batch:
        yield batch


class QuotaExhausted(Exception):
    pass


def translate_batch(token, model, batch):
    payload = {str(i): item[2] for i, item in enumerate(batch)}
    body = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    }

    for attempt in range(3):
        try:
            result = http_json(ENDPOINT, token, body)
            content = result["choices"][0]["message"]["content"]
            out = json.loads(content)
            return {int(k): v.strip() for k, v in out.items()
                    if k.isdigit() and int(k) < len(batch) and isinstance(v, str) and v.strip()}
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            if e.code == 429:
                wait = int(e.headers.get("Retry-After") or 0)
                if 0 < wait <= 90:
                    log(f"rate limited, waiting {wait}s")
                    time.sleep(wait)
                    continue
                raise QuotaExhausted(f"429 (retry after {wait}s): {detail}")
            if e.code in (401, 403):
                raise QuotaExhausted(f"{e.code}: {detail}")
            log(f"::warning::HTTP {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
            log(f"::warning::{type(e).__name__}: {e}")
        time.sleep(10 * (attempt + 1))
    return {}


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")

    plugins = http_json(SOURCE_URL)
    log(f"main repo: {len(plugins)} plugins")

    translations = {}
    if os.path.exists(OUTPUT):
        with open(OUTPUT, encoding="utf-8-sig") as f:
            translations = json.load(f)

    # Drop plugins that left the main repo.
    live = {p.get("InternalName") for p in plugins}
    for name in [n for n in translations if n not in live]:
        del translations[name]

    work = collect_work(plugins, translations)
    log(f"to translate: {len(work)} fields, {sum(len(w[2]) for w in work)} chars")

    done = requests = 0
    if work:
        model = pick_model(token)
        log(f"model: {model}")
        try:
            for batch in batches(work):
                if requests >= MAX_REQUESTS:
                    log(f"request limit ({MAX_REQUESTS}) reached; continuing next run")
                    break
                if requests:
                    time.sleep(REQUEST_INTERVAL)
                requests += 1
                result = translate_batch(token, model, batch)
                for i, translated in result.items():
                    name, field, text = batch[i]
                    translations.setdefault(name, {})[field] = {"Original": text, "Translated": translated}
                    done += 1
                log(f"request {requests}: {len(result)}/{len(batch)} translated")
        except QuotaExhausted as e:
            log(f"::warning::stopping early, quota/permission: {e}")

    ordered = {k: translations[k] for k in sorted(translations, key=str.lower) if translations[k]}
    with open(OUTPUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(ordered, f, ensure_ascii=False, indent=2)
        f.write("\n")

    remaining = len(work) - done
    log(f"translated {done} fields in {requests} requests; {len(ordered)} plugins in file; {remaining} left")


if __name__ == "__main__":
    main()
