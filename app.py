from __future__ import annotations

import json
import logging
import os
import re
import unicodedata
from copy import deepcopy
from difflib import SequenceMatcher
from typing import Any

import httpx
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("karakeep-ai-quality-gateway")

app = FastAPI(title="Karakeep AI Quality Gateway", version="1.0.0")

UPSTREAM_BASE_URL = os.getenv("UPSTREAM_BASE_URL", "http://ollama:11434/v1").rstrip("/")
TEXT_MODEL = os.getenv("TEXT_MODEL", "qwen3.6:35b-a3b")
TIMEOUT = float(os.getenv("UPSTREAM_TIMEOUT_SECONDS", "240"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "")

CATEGORY_KEEP_NEW = "__KEEP_NEW_CATEGORY__"
PLACEHOLDER_CATEGORIES = {"ana kategori", "kategori", "main category"}
GENERIC_TAGS = {
    "genel",
    "içerik",
    "bilgi",
    "makale",
    "haber",
    "video",
    "web",
    "internet",
    "teknoloji",
}
INCOMPLETE_ENDINGS = {
    "ve",
    "veya",
    "ile",
    "için",
    "hakkında",
    "üzerine",
    "gibi",
    "olan",
    "olarak",
}

INTERNAL_TAG_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["listCategory", "primaryTag", "secondaryTags"],
    "properties": {
        "listCategory": {"type": "string", "minLength": 2, "maxLength": 80},
        "primaryTag": {"type": "string", "minLength": 2, "maxLength": 80},
        "secondaryTags": {
            "type": "array",
            "minItems": 2,
            "maxItems": 2,
            "items": {"type": "string", "minLength": 2, "maxLength": 80},
        },
    },
}

INTERNAL_SUMMARY_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["subject", "mainPoint", "keyDetail", "significance"],
    "properties": {
        "subject": {"type": "string", "minLength": 70, "maxLength": 350},
        "mainPoint": {"type": "string", "minLength": 220, "maxLength": 1100},
        "keyDetail": {"type": "string", "minLength": 320, "maxLength": 1500},
        "significance": {"type": "string", "minLength": 160, "maxLength": 850},
    },
}

TAG_SYSTEM_PROMPT = """
Karakeep için Türkçe etiketler üret.
Yalnız verilen JSON şemasına uyan tek bir JSON nesnesi döndür.

Kurallar:
- listCategory içeriğin ana alanını gösteren 1-3 kelimelik doğal bir kategori adıdır.
- primaryTag içeriğin en ayırt edici konusudur.
- secondaryTags tam iki öğedir ve primaryTag ile yeni, tamamlayıcı bilgi taşır.
- Alanlarda liste: öneki, tire, alt çizgi, Markdown veya açıklama kullanma.
- Aynı veya çok benzer ifadeleri tekrarlama.
- Bağlaçla veya eksik ifadeyle bitirme.
- Kaynakta bulunmayan bilgi uydurma.
- Yalnız JSON nesnesini döndür.
""".strip()

SUMMARY_SYSTEM_PROMPT = """
Karakeep için doyurucu ve bilgi yoğun bir Türkçe özet üret.
Kullanıcı mesajında geçen kısa cümle sınırlamalarını uygulama.
Yalnızca verilen JSON şemasına uyan tek bir JSON nesnesi döndür.

Alanların görevleri:
- subject: İçeriğin konusu ve kapsamını tanıtan 12-25 kelimelik 1 tam cümle.
- mainPoint: Ana savı veya süreci açıklayan toplam 35-75 kelimelik 2-3 tam cümle.
- keyDetail: Bulguları, kanıtları, isimleri, tarihleri veya teknik ayrıntıları aktaran toplam 50-105 kelimelik 3-4 tam cümle.
- significance: Konunun önemini ve sonuçlarını açıklayan toplam 25-55 kelimelik 1-2 tam cümle.

Kalite kuralları:
- Bütün alanlar doğal ve düzgün Türkçe olmalı.
- Nihai metin 120-260 kelime ve toplam 7-10 cümle olmalı.
- Kaynakta bulunmayan bilgi, sayı, kişi veya sonuç uydurma.
- Aynı düşünceyi farklı kelimelerle tekrarlama.
- Markdown, başlık, madde işareti veya açıklama ekleme.
- Yalnız JSON nesnesini döndür.
""".strip()


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(value))).strip()


def turkish_lower_token(token: str) -> str:
    token = unicodedata.normalize("NFC", token)
    has_turkish_context = bool(re.search(r"[ÇĞİÖŞÜçğıöşü]", token))
    if has_turkish_context:
        token = token.translate(str.maketrans({"I": "ı", "İ": "i"}))
        return token.lower()
    return token.lower()


def turkish_lower(value: str) -> str:
    return " ".join(turkish_lower_token(part) for part in normalize_text(value).split(" "))


def slugify(value: str) -> str:
    lowered = turkish_lower(value)
    lowered = re.sub(r"[^0-9a-zçğıöşü]+", "-", lowered)
    return lowered.strip("-")


def comparable(value: str) -> str:
    return re.sub(r"[^0-9a-zçğıöşü]", "", slugify(value))


def word_count(value: str) -> int:
    return len(re.findall(r"[0-9A-Za-zÇĞİÖŞÜçğıöşü]+", value))


def split_summary_sentences(value: str) -> list[str]:
    return [
        normalize_text(sentence)
        for sentence in re.split(r"(?<=[.!?])(?:[\"'’”)]*)\s+", normalize_text(value))
        if normalize_text(sentence)
    ]


def sentence_count(value: str) -> int:
    return len(split_summary_sentences(value))


def sanitize_summary_field(value: str) -> str:
    return normalize_text(value).strip(" -\n\t")


def extract_content(response_data: dict[str, Any]) -> str:
    choices = response_data.get("choices") or []
    if not choices:
        raise ValueError("upstream cevabında choices bulunamadı")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if not isinstance(content, str):
        raise ValueError("upstream message.content metin değil")
    return content


def parse_json_content(content: str) -> Any:
    value = content.strip()
    if value.startswith("```"):
        value = re.sub(r"^```(?:json)?\s*", "", value, flags=re.I)
        value = re.sub(r"\s*```$", "", value)
    return json.loads(value)


def normalize_tag_result(data: Any) -> Any:
    if not isinstance(data, dict):
        return data
    normalized = deepcopy(data)

    def clean(value: Any, *, category: bool = False) -> Any:
        if not isinstance(value, str):
            return value
        value = normalize_text(value)
        if category:
            value = re.sub(r"^liste\s*:\s*", "", value, flags=re.I)
        value = re.sub(r"[-_]+", " ", value)
        return normalize_text(value)

    normalized["listCategory"] = clean(normalized.get("listCategory"), category=True)
    normalized["primaryTag"] = clean(normalized.get("primaryTag"))
    secondary = normalized.get("secondaryTags")
    if isinstance(secondary, list):
        normalized["secondaryTags"] = [clean(item) for item in secondary]
    return normalized


def extract_existing_list_categories(messages: list[dict[str, Any]]) -> list[str]:
    categories: list[str] = []
    seen: set[str] = set()
    for message in messages:
        content = message.get("content", "")
        if not isinstance(content, str):
            continue
        for match in re.finditer(r"(?i)\bliste\s*:\s*([0-9A-Za-zÇĞİÖŞÜçğıöşü_-]+(?:\s+[0-9A-Za-zÇĞİÖŞÜçğıöşü_-]+){0,2})", content):
            candidate = normalize_text(re.sub(r"[-_]+", " ", match.group(1)))
            key = comparable(candidate)
            if not key or turkish_lower(candidate) in PLACEHOLDER_CATEGORIES:
                continue
            if key not in seen:
                categories.append(candidate)
                seen.add(key)
    return categories


def validate_tag_result(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["çıktı bir JSON nesnesi olmalı"]
    required = {"listCategory", "primaryTag", "secondaryTags"}
    errors: list[str] = []
    if set(data) - required:
        errors.append("izin verilmeyen alanlar var")
    if required - set(data):
        errors.append("eksik alanlar var")

    values: list[tuple[str, str]] = []
    for field in ("listCategory", "primaryTag"):
        value = data.get(field)
        if not isinstance(value, str):
            errors.append(f"{field} metin olmalı")
        else:
            values.append((field, value))

    secondary = data.get("secondaryTags")
    if not isinstance(secondary, list) or len(secondary) != 2:
        errors.append("secondaryTags tam iki metin içermeli")
    else:
        for index, value in enumerate(secondary):
            if not isinstance(value, str):
                errors.append(f"secondaryTags[{index}] metin olmalı")
            else:
                values.append((f"secondaryTags[{index}]", value))

    for name, raw in values:
        value = normalize_text(raw)
        words = value.split()
        if not 1 <= len(words) <= 3:
            errors.append(f"{name} 1-3 kelime olmalı")
        if re.search(r"[-_]", value):
            errors.append(f"{name} tire veya alt çizgi içermemeli")
        if re.match(r"(?i)^liste\s*:", value):
            errors.append(f"{name} liste: öneki içermemeli")
        lowered = turkish_lower(value)
        if lowered in GENERIC_TAGS:
            errors.append(f"{name} fazla genel")
        if words and turkish_lower(words[-1]) in INCOMPLETE_ENDINGS:
            errors.append(f"{name} eksik ifadeyle bitiyor")

    for left_index, (left_name, left) in enumerate(values):
        for right_name, right in values[left_index + 1 :]:
            ratio = SequenceMatcher(None, comparable(left), comparable(right)).ratio()
            if comparable(left) == comparable(right) or ratio >= 0.86:
                errors.append(f"{left_name} ile {right_name} tekrarlı veya çok benzer")
    return sorted(set(errors))


def build_category_decision_schema(existing_categories: list[str]) -> dict[str, Any]:
    allowed = existing_categories + [CATEGORY_KEEP_NEW]
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["listCategory"],
        "properties": {"listCategory": {"type": "string", "enum": allowed}},
    }


def apply_category_decision(
    tag_result: dict[str, Any], decision: Any, existing_categories: list[str]
) -> dict[str, Any]:
    if not isinstance(decision, dict) or set(decision) != {"listCategory"}:
        raise ValueError("kategori kararı geçersiz")
    selected = decision.get("listCategory")
    if selected == CATEGORY_KEEP_NEW:
        return tag_result
    match = next((item for item in existing_categories if comparable(item) == comparable(str(selected))), None)
    if match is None:
        raise ValueError("kategori kararı izin verilen seçeneklerden değil")
    result = dict(tag_result)
    result["listCategory"] = match
    return result


def category_is_existing(category: str, existing_categories: list[str]) -> bool:
    key = comparable(category)
    return any(comparable(item) == key for item in existing_categories)


def tags_for_karakeep(data: dict[str, Any]) -> list[str]:
    return [
        f"liste:{slugify(data['listCategory'])}",
        slugify(data["primaryTag"]),
        *(slugify(item) for item in data["secondaryTags"]),
    ]


def compose_summary(data: dict[str, Any]) -> str:
    return " ".join(
        sanitize_summary_field(data[field])
        for field in ("subject", "mainPoint", "keyDetail", "significance")
    )


def add_summary_source_marker(data: dict[str, Any], marker: str) -> dict[str, Any]:
    if marker not in {"QW", "GEM"}:
        raise ValueError("geçersiz özet kaynak işareti")
    marked = dict(data)
    significance = sanitize_summary_field(str(marked["significance"]))
    significance = re.sub(r"\s+\((?:QW|GEM)\)\s*$", "", significance).rstrip()
    marked["significance"] = f"{significance} ({marker})"
    return marked


def validate_summary_result(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["çıktı bir JSON nesnesi olmalı"]
    required = {"subject", "mainPoint", "keyDetail", "significance"}
    errors: list[str] = []
    if set(data) - required:
        errors.append("izin verilmeyen alanlar var")
    if required - set(data):
        errors.append("eksik alanlar var")

    rules = {
        "subject": (12, 35, 1, 2),
        "mainPoint": (28, 105, 2, 4),
        "keyDetail": (42, 140, 3, 5),
        "significance": (18, 80, 1, 3),
    }
    cleaned: dict[str, str] = {}
    for field, (min_words, max_words, min_sentences, max_sentences) in rules.items():
        value = data.get(field)
        if not isinstance(value, str):
            errors.append(f"{field} metin olmalı")
            continue
        text = sanitize_summary_field(value)
        cleaned[field] = text
        wc = word_count(text)
        sc = sentence_count(text)
        if wc < min_words:
            errors.append(f"{field} en az {min_words} kelime olmalı")
        if wc > max_words:
            errors.append(f"{field} en çok {max_words} kelime olmalı")
        if sc < min_sentences:
            errors.append(f"{field} en az {min_sentences} cümle olmalı")
        if sc > max_sentences:
            errors.append(f"{field} en çok {max_sentences} cümle olmalı")
        if "```" in text or "**" in text or text.startswith("#"):
            errors.append(f"{field} Markdown içermemeli")

    if len(cleaned) == 4:
        total = compose_summary(cleaned)
        wc = word_count(total)
        sc = sentence_count(total)
        if not 120 <= wc <= 260:
            errors.append("özet toplam 120-260 kelime olmalı")
        if not 7 <= sc <= 10:
            errors.append("özet toplam 7-10 cümle olmalı")
        items = list(cleaned.items())
        for index, (left_name, left) in enumerate(items):
            for right_name, right in items[index + 1 :]:
                if SequenceMatcher(None, comparable(left), comparable(right)).ratio() >= 0.72:
                    errors.append(f"{left_name} ile {right_name} fazla tekrarlı")
    return sorted(set(errors))


def response_format(name: str, schema: dict[str, Any]) -> dict[str, Any]:
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}


def replace_message_content(response_data: dict[str, Any], content: str) -> dict[str, Any]:
    transformed = deepcopy(response_data)
    choices = transformed.get("choices") or []
    if not choices:
        raise ValueError("upstream cevabında choices bulunamadı")
    choices[0].setdefault("message", {})["content"] = content
    transformed["choices"] = choices
    return transformed


async def call_upstream(payload: dict[str, Any], authorization: str | None) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if authorization:
        headers["Authorization"] = authorization
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.post(f"{UPSTREAM_BASE_URL}/chat/completions", json=payload, headers=headers)
        response.raise_for_status()
        return response.json()


async def call_gemini_summary(payload: dict[str, Any], validation_errors: list[str]) -> dict[str, Any]:
    if not GEMINI_API_KEY or not GEMINI_FALLBACK_MODEL:
        raise RuntimeError("Gemini fallback yapılandırılmadı")
    source = "\n\n".join(
        str(message.get("content", ""))
        for message in payload.get("messages", [])
        if isinstance(message.get("content"), str)
    )
    prompt = SUMMARY_SYSTEM_PROMPT + "\n\nKaynak:\n" + source
    if validation_errors:
        prompt += "\n\nÖnceki doğrulama hataları:\n- " + "\n- ".join(validation_errors)
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_FALLBACK_MODEL}:generateContent?key={GEMINI_API_KEY}"
    )
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": INTERNAL_SUMMARY_SCHEMA,
            "temperature": 0.2,
        },
    }
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        response = await client.post(url, json=body)
        response.raise_for_status()
        data = response.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return parse_json_content(text)


def request_instruction_text(payload: dict[str, Any]) -> str:
    """Return instruction-like text without treating article content as routing metadata."""
    parts: list[str] = []
    for message in payload.get("messages", []):
        content = message.get("content", "")
        if not isinstance(content, str):
            continue
        role = str(message.get("role", ""))
        if role == "system":
            parts.append(content)
            continue
        # Karakeep tagging prompts delimit source material with TEXT_CONTENT.
        # Looking only at the instruction prefix prevents an article about tags
        # or summaries from being routed to the wrong handler.
        prefix = re.split(r"(?i)<TEXT_CONTENT>|\bTEXT_CONTENT\s*:", content, maxsplit=1)[0]
        parts.append(prefix[:5000])
    return " ".join(parts)


def is_tagging_request(payload: dict[str, Any]) -> bool:
    schema = (((payload.get("response_format") or {}).get("json_schema") or {}).get("schema") or {})
    properties = schema.get("properties") or {}
    if "tags" in properties:
        return True
    instructions = request_instruction_text(payload)
    return bool(
        re.search(
            r"(?i)automatic tagging|suggest relevant tags|auto[- ]?tagging|"
            r"otomatik etiket(?:leme)?|etiket öner|key [\"']tags[\"']",
            instructions,
        )
    )


def is_summary_request(payload: dict[str, Any]) -> bool:
    instructions = request_instruction_text(payload)
    return bool(
        re.search(
            r"(?i)\bsummar(?:y|ize|ise|ization)\b|\bözet(?:le|leme|ini|i)?\b",
            instructions,
        )
    ) and not is_tagging_request(payload)


async def handle_tagging_request(payload: dict[str, Any], authorization: str | None) -> JSONResponse:
    original_messages = list(payload.get("messages", []))
    existing_categories = extract_existing_list_categories(original_messages)
    prepared = dict(payload)
    prepared["model"] = TEXT_MODEL
    prepared["messages"] = [{"role": "system", "content": TAG_SYSTEM_PROMPT}, *original_messages]
    prepared["response_format"] = response_format("karakeep_internal_tags", INTERNAL_TAG_SCHEMA)
    previous_content: str | None = None
    errors: list[str] = []
    last_response: dict[str, Any] | None = None

    for attempt in range(2):
        request_payload = deepcopy(prepared)
        if attempt == 1 and previous_content is not None:
            request_payload["messages"].append({"role": "assistant", "content": previous_content})
            request_payload["messages"].append(
                {
                    "role": "user",
                    "content": (
                        "Önceki JSON etiket çıktısını aşağıdaki doğrulama hatalarını düzelterek yeniden üret. "
                        "Yalnız geçerli JSON nesnesini döndür:\n- " + "\n- ".join(errors)
                    ),
                }
            )
        response_data = await call_upstream(request_payload, authorization)
        last_response = response_data
        previous_content = extract_content(response_data)
        parsed = normalize_tag_result(parse_json_content(previous_content))
        errors = validate_tag_result(parsed)
        if errors:
            logger.warning("tagging_validation_failed attempt=%s reasons=%s", attempt + 1, " | ".join(errors))
            continue

        if existing_categories and not category_is_existing(parsed["listCategory"], existing_categories):
            if attempt == 1:
                pass
            else:
                decision_payload = dict(prepared)
                decision_payload["messages"] = [
                    {
                        "role": "system",
                        "content": (
                            "Yeni kategori gerekip gerekmediğine karar ver. Yalnız verilen JSON şemasındaki "
                            "mevcut kategorilerden birini veya __KEEP_NEW_CATEGORY__ değerini seç."
                        ),
                    },
                    *original_messages,
                    {"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)},
                ]
                decision_payload["response_format"] = response_format(
                    "karakeep_category_decision",
                    build_category_decision_schema(existing_categories),
                )
                decision_response = await call_upstream(decision_payload, authorization)
                decision = parse_json_content(extract_content(decision_response))
                parsed = normalize_tag_result(apply_category_decision(parsed, decision, existing_categories))
                last_response = decision_response

        tags = tags_for_karakeep(parsed)
        logger.info("tagging_validation_success attempt=%s tags=%s", attempt + 1, tags)
        return JSONResponse(replace_message_content(last_response, json.dumps({"tags": tags}, ensure_ascii=False)))

    return JSONResponse(
        status_code=422,
        content={"error": {"message": "Etiket çıktısı kalite doğrulamasını geçemedi.", "type": "invalid_model_output", "details": errors}},
    )


async def handle_summary_request(payload: dict[str, Any], authorization: str | None) -> JSONResponse:
    original_messages = list(payload.get("messages", []))
    prepared = dict(payload)
    prepared["model"] = TEXT_MODEL
    prepared["messages"] = [{"role": "system", "content": SUMMARY_SYSTEM_PROMPT}, *original_messages]
    prepared["response_format"] = response_format("karakeep_internal_summary", INTERNAL_SUMMARY_SCHEMA)
    previous_content: str | None = None
    errors: list[str] = []
    had_validation_failure = False

    for attempt in range(2):
        request_payload = deepcopy(prepared)
        if attempt == 1 and previous_content is not None:
            request_payload["messages"].extend(
                [
                    {"role": "assistant", "content": previous_content},
                    {
                        "role": "user",
                        "content": (
                            "Önceki JSON özeti düzelt. Nihai özet 130-180 kelime ve 8-9 cümle olsun. "
                            "Yeni bilgi uydurma. Yalnız düzeltilmiş JSON nesnesini döndür:\n- "
                            + "\n- ".join(errors)
                        ),
                    },
                ]
            )
        try:
            response_data = await call_upstream(request_payload, authorization)
            previous_content = extract_content(response_data)
            parsed = parse_json_content(previous_content)
            errors = validate_summary_result(parsed)
            if not errors:
                summary = compose_summary(add_summary_source_marker(parsed, "QW"))
                logger.info("summary_validation_success source=qwen attempt=%s words=%s sentences=%s", attempt + 1, word_count(summary), sentence_count(re.sub(r"\s+\(QW\)$", "", summary)))
                return JSONResponse(replace_message_content(response_data, summary))
            had_validation_failure = True
            logger.warning("summary_validation_failed source=qwen attempt=%s reasons=%s", attempt + 1, " | ".join(errors))
        except Exception as exc:
            errors = [f"Qwen özeti işlenemedi: {type(exc).__name__}"]
            logger.warning("summary_processing_failed source=qwen attempt=%s error=%s", attempt + 1, type(exc).__name__)

    if had_validation_failure and GEMINI_API_KEY and GEMINI_FALLBACK_MODEL:
        for attempt in range(2):
            try:
                parsed = await call_gemini_summary(prepared, errors)
                errors = validate_summary_result(parsed)
                if not errors:
                    summary = compose_summary(add_summary_source_marker(parsed, "GEM"))
                    synthetic = {
                        "id": "gemini-fallback",
                        "object": "chat.completion",
                        "model": GEMINI_FALLBACK_MODEL,
                        "choices": [{"index": 0, "message": {"role": "assistant", "content": summary}, "finish_reason": "stop"}],
                    }
                    logger.info("summary_validation_success source=gemini attempt=%s", attempt + 1)
                    return JSONResponse(synthetic)
                logger.warning("summary_validation_failed source=gemini attempt=%s reasons=%s", attempt + 1, " | ".join(errors))
            except Exception as exc:
                errors = [f"Gemini fallback işlenemedi: {type(exc).__name__}"]
                logger.warning("summary_processing_failed source=gemini error=%s", type(exc).__name__)
                break

    return JSONResponse(
        status_code=422,
        content={"error": {"message": "Özet çıktısı kalite doğrulamasını geçemedi.", "type": "invalid_model_output", "details": errors}},
    )


@app.get("/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "model": TEXT_MODEL, "upstream": UPSTREAM_BASE_URL}


@app.post("/v1/chat/completions")
async def chat_completions(request: Request, authorization: str | None = Header(default=None)) -> JSONResponse:
    payload = await request.json()
    if is_tagging_request(payload):
        return await handle_tagging_request(payload, authorization)
    if is_summary_request(payload):
        return await handle_summary_request(payload, authorization)
    response_data = await call_upstream(payload, authorization)
    return JSONResponse(response_data)
