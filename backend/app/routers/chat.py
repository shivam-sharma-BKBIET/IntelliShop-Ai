from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import uuid
import logging
from ..database import get_db
from ..schemas import ChatMessage, ChatResponse, IntentSchema
from ..services.watsonx_service import watsonx_service
from ..services.product_service import product_service
from ..services.live_store_service import build_external_store_links
from ..services.recommendation_service import _buy_recommendation
from ..security import validate_user_input, sanitize_external_content, get_current_user_or_public
from .. import models

router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger(__name__)

# In-memory conversation store (stateless per restart; migrate to Redis for prod)
_conversations: dict = {}
_MAX_CONV_TURNS = 20
_FOLLOWUP_CUES = {
    "compare", "which", "better", "best", "cheaper", "budget", "price", "prices",
    "store", "stores", "battery", "gaming", "camera", "pros", "cons", "buy",
    "wait", "specs", "why", "explain", "difference", "vs", "versus", "under",
    "below", "alternative", "alternatives", "review", "reviews", "trust",
}


_CHAT_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "from", "what", "which", "when", "where",
    "how", "why", "who", "can", "you", "your", "are", "was", "were", "will", "should",
    "would", "could", "have", "has", "had", "buy", "now", "wait", "better", "price",
    "prices", "best", "good", "top", "cheap", "cheaper", "under", "below", "between",
    "tell", "about", "compare", "check", "review", "reviews", "trust", "score", "need",
    "want", "looking", "find", "show", "give", "some", "any", "hello", "hey", "please",
    "recommend", "suggest", "help", "work", "time", "options", "option", "one", "or",
}

def _short_title(name: str) -> str:
    words = (name or "").split()
    return " ".join(words[:4]) if len(words) > 4 else (name or "Product")


def _build_followups(user_input: str, intent_dict: dict, matched: list) -> list:
    if not matched:
        return [
            "Best laptop under ₹60,000 for coding",
            "Best 5G smartphone under ₹25,000",
            "Top noise-cancelling headphones",
        ]
    followups = []
    first = _short_title(matched[0].get("product_name", "Top Pick"))
    if len(matched) >= 2:
        second = _short_title(matched[1].get("product_name", "Runner-Up"))
        followups.append(f"Compare {first} vs {second}")
    budget = intent_dict.get("budget") or matched[0].get("price")
    if budget and float(budget) >= 20000:
        lower = int((float(budget) * 0.78) // 1000 * 1000)
        if lower >= 5000:
            followups.append(f"Show cheaper options under ₹{lower:,}")
    followups.append(f"Should I buy {first} now or wait?")
    followups.append(f"Check pros, cons & review trust for {first}")
    return followups[:3]


@router.post("", response_model=ChatResponse)
async def chat(
    message: ChatMessage,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_or_public),
):
    conv_id = message.conversation_id or str(uuid.uuid4())
    user_input = validate_user_input(message.message)
    if not user_input:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    # Build context summary from recent multi-turn history
    history = _conversations.get(conv_id, [])
    if len(history) > _MAX_CONV_TURNS:
        history = history[-_MAX_CONV_TURNS:]
    prev_turn = history[-1] if history else None

    context = dict(message.context or {})
    context["summary"] = "\n".join(
        f"User: {c['user'][:80]} -> Assistant: {c['assistant'][:140]}"
        for c in history[-2:]
    ) or "None"

    # Fast local intent parse + multi-turn context carryover
    intent_dict = watsonx_service._demo_intent(user_input)
    ql = user_input.lower()
    tokens = {t.strip(".,?!'\"") for t in ql.split() if len(t) > 1}
    is_followup = bool(prev_turn and (tokens & _FOLLOWUP_CUES))

    if is_followup and prev_turn:
        prev_intent = prev_turn.get("intent") or {}
        if not intent_dict.get("category") and prev_intent.get("category"):
            intent_dict["category"] = prev_intent["category"]
        if not intent_dict.get("brands") and prev_intent.get("brands") and not intent_dict.get("budget"):
            intent_dict["brands"] = prev_intent["brands"]

    intent_obj = IntentSchema(**watsonx_service._normalise_intent(dict(intent_dict)))
    matched = []

    # Check non-stopword product tokens if no structured category or brand was parsed
    meaningful_tokens = [
        t.strip(".,?!'\"") for t in ql.split()
        if len(t.strip(".,?!'\"")) > 2 and t.strip(".,?!'\"") not in _CHAT_STOPWORDS
    ]
    is_product_search = bool(intent_obj.category or intent_obj.brands or meaningful_tokens)

    # Check if user introduced new product/entity tokens not present in the previous turn's products
    prev_products_blob = " ".join(
        f"{p.get('product_name', '')} {p.get('brand', '')} {p.get('category', '')}".lower()
        for p in ((prev_turn or {}).get("products") or [])
    )
    new_entity_tokens = [
        tok for tok in meaningful_tokens
        if tok not in _FOLLOWUP_CUES and tok not in prev_products_blob
    ]

    # If user asks a direct follow-up about previously shown items without changing filters or introducing a new product, reuse them
    reusable_prev = (
        is_followup
        and prev_turn
        and prev_turn.get("products")
        and not intent_dict.get("budget")
        and not intent_dict.get("brands")
        and not watsonx_service._demo_intent(user_input).get("category")
        and not new_entity_tokens
    )
    if reusable_prev:
        matched = list(prev_turn["products"])
        if any(w in ql for w in ("cheap", "cheaper", "lowest", "low price", "sasta")):
            matched.sort(key=lambda x: float(x.get("price") or 0))
    elif is_product_search:
        if not intent_obj.category and prev_turn and prev_turn.get("intent", {}).get("category") and is_followup:
            intent_obj.category = prev_turn["intent"]["category"]
        matched = product_service.search_catalog_fast(intent_obj, max_results=4, db=db)
        if not intent_obj.category and not intent_obj.brands:
            matched = [
                p for p in matched
                if any(
                    tok in f"{p.get('product_name', '')} {p.get('brand', '')} {p.get('category', '')}".lower()
                    for tok in meaningful_tokens
                )
            ]

    enriched_matches = []
    recommended_cards = []
    catalog_lines = []
    sources = []
    products_mentioned = []

    # Preload any cached SQLite cross-store listings in 1 fast query (<1ms, zero network stall)
    cached_deals_map: dict = {}
    if matched and db is not None:
        m_ids = [p["id"] for p in matched[:4]]
        for sl in db.query(models.StoreListing).filter(models.StoreListing.product_id.in_(m_ids)).all():
            cached_deals_map.setdefault(sl.product_id, []).append({
                "store_name": sl.store_name,
                "store_url": sl.store_url,
                "effective_price": sl.effective_price,
                "in_stock": bool(sl.in_stock),
            })

    for idx, p in enumerate(matched[:4]):
        ext_links = build_external_store_links(p.get("product_name", "product"))
        store_deals = sorted(
            cached_deals_map.get(p["id"], []),
            key=lambda x: (not x["in_stock"], x["effective_price"]),
        )
        if store_deals:
            best_store = store_deals[0]["store_name"]
            lowest_price = store_deals[0]["effective_price"]
        else:
            best_store = p.get("source")
            lowest_price = p.get("price")

        buy_verdict, buy_conf, buy_reason = _buy_recommendation(p, intent_obj)
        specs = p.get("specifications") or {}
        clean_specs = {
            str(k): str(v) for k, v in list(specs.items())[:4]
            if v is not None and str(v).strip()
        }

        enriched = {
            **p,
            "best_store": best_store,
            "lowest_store_price": lowest_price,
            "buy_recommendation": buy_verdict.value,
            "buy_reason": buy_reason,
        }
        enriched_matches.append(enriched)
        products_mentioned.append(p["product_name"])
        if p.get("source_url"):
            sources.append(p["source_url"])

        if idx < 3:
            recommended_cards.append({
                "id": p["id"],
                "product_name": p["product_name"],
                "brand": p.get("brand") or "",
                "category": p.get("category") or "",
                "price": p.get("price") or 0,
                "original_price": p.get("original_price"),
                "discount": p.get("discount") or 0,
                "currency": p.get("currency") or "INR",
                "rating": p.get("rating") or 0,
                "review_count": p.get("review_count") or 0,
                "review_trust_score": p.get("review_trust_score") or 75,
                "specifications": clean_specs,
                "source": p.get("source") or "",
                "source_url": p.get("source_url") or "",
                "best_store": best_store,
                "lowest_store_price": lowest_price,
                "buy_recommendation": buy_verdict.value,
                "buy_confidence": buy_conf,
                "buy_reason": buy_reason,
                "store_deals": store_deals[:3],
                "external_links": ext_links,
            })

        spec_summary = ", ".join(f"{k}={v}" for k, v in clean_specs.items()) or "Standard specs"
        disc_txt = f", Discount {float(p.get('discount') or 0):.0f}%" if p.get("discount") else ""
        p_price = float(p.get("price") or 0)
        p_low = float(lowest_price or p_price)
        p_rat = float(p.get("rating") or 0)
        p_trust = float(p.get("review_trust_score") or 75)
        catalog_lines.append(
            f"- {p['product_name']} ({p.get('brand', '')}): Listed ₹{p_price:,.0f}{disc_txt}, "
            f"Best Store {best_store} at ₹{p_low:,.0f}, Rating {p_rat}/5 ({p.get('review_count', 0)} reviews), "
            f"Review Trust {p_trust:.0f}/100, Verdict {buy_verdict.value} ({buy_reason}), Specs [{spec_summary}]"
        )

    context["budget"] = intent_obj.budget
    context["matched_products"] = enriched_matches
    context["catalog_context"] = "\n".join(catalog_lines) if catalog_lines else "No specific product matched."

    response_text = watsonx_service.chat_response(user_input, context)
    response_text = sanitize_external_content(response_text)

    history.append({
        "user": user_input,
        "assistant": response_text,
        "intent": intent_obj.model_dump(),
        "products": matched[:4],
    })
    _conversations[conv_id] = history

    return ChatResponse(
        message=response_text,
        conversation_id=conv_id,
        sources=sources,
        products_mentioned=products_mentioned,
        recommended_products=recommended_cards,
        intent=intent_obj.model_dump(),
        suggested_followups=_build_followups(user_input, intent_obj.model_dump(), matched),
        demo_mode=watsonx_service.demo_mode,
    )


@router.delete("/{conversation_id}", status_code=204)
async def clear_conversation(conversation_id: str):
    _conversations.pop(conversation_id, None)
