"""
Live product data service — fetches real products, prices, and multi-store offers
from Indian e-commerce platforms via live_store_service and persists them in SQLite.
"""
import uuid
import re
import logging
import threading
from difflib import SequenceMatcher
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from ..schemas import IntentSchema
from .live_store_service import (
    build_retail_query,
    build_external_store_links,
    search_all_live_stores,
    fetch_live_cross_store_offers,
    fetch_live_reviews,
    _clean_text,
    _STOP_WORDS,
)

logger = logging.getLogger(__name__)


class ProductService:
    _CATEGORY_MIN_PRICE = {
        "laptop": 12000.0,
        "television": 6500.0,
        "smartphone": 4500.0,
        "tablet": 4500.0,
    }

    _CATEGORY_MAP = {
        "laptops": "laptop", "notebook": "laptop", "notebooks": "laptop",
        "phones": "smartphone", "phone": "smartphone", "mobile": "smartphone",
        "mobiles": "smartphone", "smartphones": "smartphone", "cellphone": "smartphone",
        "headphone": "headphones", "earphone": "headphones", "earphones": "headphones",
        "earbuds": "headphones", "earbud": "headphones", "audio": "headphones",
        "tv": "television", "tvs": "television", "televisions": "television",
        "tablet": "tablet", "tablets": "tablet", "ipad": "tablet",
        "shoes": "footwear", "sneakers": "footwear", "shoe": "footwear", "sneaker": "footwear",
        "watch": "smartwatch", "watches": "smartwatch", "smartwatches": "smartwatch",
        "apparel": "clothing", "fashion": "clothing", "clothes": "clothing",
        "garment": "clothing", "garments": "clothing", "menswear": "clothing", "womenswear": "clothing",
        "jeans": "clothing", "denim": "clothing", "shirt": "clothing", "shirts": "clothing",
        "t-shirt": "clothing", "tshirt": "clothing", "jacket": "clothing", "jackets": "clothing",
        "dress": "clothing", "dresses": "clothing", "kurta": "clothing", "hoodie": "clothing",
        "cameras": "camera", "perfume": "beauty", "perfumes": "beauty", "skincare": "beauty",
        "makeup": "beauty", "cosmetics": "beauty", "gaming chair": "furniture", "chair": "furniture",
        "book": "books", "appliance": "home_appliance", "appliances": "home_appliance",
    }

    _BRAND_ALIASES = {
        "apple": {"apple", "iphone", "ipad", "macbook", "airpods", "imac"},
        "xiaomi": {"xiaomi", "redmi", "poco", "mi"},
        "samsung": {"samsung", "galaxy"},
        "google": {"google", "pixel"},
        "oneplus": {"oneplus", "nord"},
        "sony": {"sony", "bravia", "playstation", "ps5"},
        "asus": {"asus", "rog", "vivobook", "zenbook"},
        "lenovo": {"lenovo", "thinkpad", "ideapad", "legion"},
        "dell": {"dell", "xps", "inspiron", "alienware"},
        "hp": {"hp", "pavilion", "victus", "spectre", "envy", "omnibook"},
        "acer": {"acer", "aspire", "nitro", "predator"},
        "nothing": {"nothing", "cmf"},
        "motorola": {"motorola", "moto"},
        "boat": {"boat", "airdopes"},
    }

    _GENERIC_CATEGORY_WORDS = {
        "laptop", "laptops", "notebook", "notebooks", "smartphone", "smartphones",
        "phone", "phones", "mobile", "mobiles", "headphone", "headphones",
        "earphone", "earphones", "earbud", "earbuds", "headset", "smartwatch",
        "watch", "watches", "tablet", "tablets", "tv", "tvs", "television",
        "televisions", "shoe", "shoes", "sneaker", "sneakers", "footwear",
        "jeans", "denim", "shirt", "shirts", "tshirt", "t-shirt", "jacket",
        "dress", "kurta", "clothing", "apparel", "fashion", "camera", "cameras",
        "makeup", "skincare", "cosmetics", "beauty", "book", "books", "furniture",
        "product", "products", "electronics", "accessories", "accessory",
        "device", "gadget", "item", "items", "men", "mens", "women", "womens",
        "boys", "girls", "kids",
    }

    _MODIFIER_TOKENS = {
        "pro", "max", "plus", "ultra", "mini", "lite", "air", "se", "fe",
        "5g", "4g", "4k", "hd", "fhd", "oled", "qled", "amoled",
        "wireless", "bluetooth", "anc", "noise", "cancelling",
        "black", "white", "blue", "red", "grey", "gray", "silver", "gold",
        "green", "pink", "orange", "titanium", "128gb", "256gb", "512gb",
        "1tb", "2tb", "8gb", "16gb", "24gb", "32gb", "gen", "edition",
        "series", "new", "latest",
    }

    def _normalise_category(self, raw: str) -> str:
        return self._CATEGORY_MAP.get(raw.lower().strip(), raw.lower().strip())

    _warmup_lock = threading.Lock()

    def warm_live_catalog_if_empty(self, db) -> None:
        """Populate SQLite with initial live retail products on first run if empty."""
        from .. import models
        if db.query(models.Product).count() > 0:
            return
        with self._warmup_lock:
            if db.query(models.Product).count() > 0:
                return
            try:
                live_items: List[Dict[str, Any]] = []
                for seed_q in ("smartphone 5G", "laptop 16GB"):
                    live_items.extend(search_all_live_stores(seed_q, limit_per_store=3))
                if live_items:
                    self._enrich_and_persist_products(live_items, IntentSchema(raw_query="trending"), db=db)
                    logger.info("Warmed SQLite catalog with %d live retail products", len(live_items))
            except Exception as exc:
                logger.warning("Initial live catalog warm-up skipped: %s", exc)

    def _compute_live_metrics(self, product: Dict[str, Any], intent: IntentSchema) -> Dict[str, Any]:
        rating = float(product.get("rating") or 4.0)
        rev_count = int(product.get("review_count") or 0)
        discount = float(product.get("discount") or 0.0)
        specs = product.get("specifications") or {}
        seller_rating = float((product.get("seller") or {}).get("rating") or 4.2)

        # Trust score grounded in store rating, review volume & seller reputation
        volume_bonus = min(15.0, (rev_count / 50.0) * 5.0) if rev_count > 0 else 5.0
        trust = round(min(98.0, max(55.0, 52.0 + rating * 6.0 + seller_rating * 2.5 + volume_bonus)), 1)

        # Trend score grounded in discount + popularity
        trend = round(min(96.0, max(45.0, 55.0 + min(discount, 30.0) * 0.8 + min(rev_count / 25.0, 18.0))), 1)

        # Data confidence based on completeness of live fields
        filled = sum([
            bool(product.get("price")),
            bool(product.get("source_url")),
            bool(specs),
            rev_count > 0,
            bool(product.get("brand")),
        ])
        confidence = round(min(98.0, 65.0 + filled * 6.5), 1)

        product["review_trust_score"] = trust
        product["trend_score"] = trend
        product["data_confidence"] = confidence
        product["value_score"] = self.calculate_value_score(product, intent)
        return product

    def _enrich_and_persist_products(
        self, items: List[Dict[str, Any]], intent: IntentSchema, db=None
    ) -> List[Dict[str, Any]]:
        from .. import models

        enriched: List[Dict[str, Any]] = []
        seen_ids = set()
        for raw in items:
            p = dict(raw)
            p["product_name"] = _clean_text(p.get("product_name")) or "Product"
            p["brand"] = _clean_text(p.get("brand")) or "Generic"
            if not p.get("id"):
                p["id"] = str(uuid.uuid4())
            if p["id"] in seen_ids:
                continue
            seen_ids.add(p["id"])
            self._compute_live_metrics(p, intent)
            enriched.append(p)

        if db is not None and enriched:
            p_ids = [p["id"] for p in enriched]
            existing_map = {
                row.id: row
                for row in db.query(models.Product).filter(models.Product.id.in_(p_ids)).all()
            }
            today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            # Batch-fetch latest recorded price per product to avoid N+1 queries
            latest_price_map: Dict[str, tuple[Optional[str], float]] = {}
            ph_rows = (
                db.query(models.PriceHistory)
                .filter(models.PriceHistory.product_id.in_(p_ids))
                .order_by(models.PriceHistory.recorded_at.desc())
                .all()
            )
            for ph in ph_rows:
                if ph.product_id not in latest_price_map:
                    day_s = ph.recorded_at.strftime("%Y-%m-%d") if ph.recorded_at else None
                    latest_price_map[ph.product_id] = (day_s, float(ph.price))

            now_utc = datetime.now(timezone.utc)
            for p in enriched:
                existing = existing_map.get(p["id"])
                if existing:
                    existing.product_name = p["product_name"]
                    existing.brand = p.get("brand")
                    existing.category = p.get("category")
                    existing.source = p.get("source")
                    existing.source_url = p.get("source_url")
                    existing.price = p.get("price")
                    existing.original_price = p.get("original_price")
                    existing.discount = p.get("discount")
                    existing.rating = p.get("rating")
                    existing.review_count = p.get("review_count")
                    existing.availability = p.get("availability")
                    existing.specifications = p.get("specifications") or {}
                    existing.seller = p.get("seller") or {}
                    existing.shipping = p.get("shipping") or {}
                    existing.return_policy = p.get("return_policy") or {}
                    existing.sustainability = p.get("sustainability") or {}
                    existing.review_trust_score = p.get("review_trust_score")
                    existing.value_score = p.get("value_score")
                    existing.trend_score = p.get("trend_score")
                    existing.data_confidence = p.get("data_confidence")
                    existing.last_updated = now_utc
                else:
                    db.add(models.Product(
                        id=p["id"],
                        product_name=p["product_name"],
                        brand=p.get("brand"),
                        category=p.get("category"),
                        source=p.get("source"),
                        source_url=p.get("source_url"),
                        price=p.get("price"),
                        currency=p.get("currency", "INR"),
                        original_price=p.get("original_price"),
                        discount=p.get("discount"),
                        rating=p.get("rating"),
                        review_count=p.get("review_count"),
                        availability=p.get("availability"),
                        specifications=p.get("specifications") or {},
                        seller=p.get("seller") or {},
                        shipping=p.get("shipping") or {},
                        return_policy=p.get("return_policy") or {},
                        sustainability=p.get("sustainability") or {},
                        review_trust_score=p.get("review_trust_score"),
                        value_score=p.get("value_score"),
                        trend_score=p.get("trend_score"),
                        data_confidence=p.get("data_confidence"),
                    ))

                if p.get("price"):
                    prev = latest_price_map.get(p["id"])
                    if not prev or prev[0] != today_str or prev[1] != float(p["price"]):
                        db.add(models.PriceHistory(
                            id=str(uuid.uuid4()),
                            product_id=p["id"],
                            price=float(p["price"]),
                            currency=p.get("currency", "INR"),
                            source=p.get("source") or "Live Store",
                        ))
            db.commit()
        return enriched

    def _product_to_dict(self, row) -> Dict[str, Any]:
        return {
            "id": row.id,
            "product_name": row.product_name,
            "brand": row.brand,
            "category": row.category,
            "source": row.source,
            "source_url": row.source_url,
            "price": row.price,
            "currency": row.currency or "INR",
            "original_price": row.original_price,
            "discount": row.discount,
            "rating": row.rating,
            "review_count": row.review_count,
            "availability": row.availability,
            "specifications": row.specifications or {},
            "seller": row.seller or {},
            "shipping": row.shipping or {},
            "return_policy": row.return_policy or {},
            "sustainability": row.sustainability or {},
            "review_trust_score": row.review_trust_score,
            "value_score": row.value_score,
            "trend_score": row.trend_score,
            "data_confidence": row.data_confidence,
            "last_updated": row.last_updated,
        }

    def list_all_products(self, db=None) -> List[Dict[str, Any]]:
        if db is not None:
            from .. import models
            rows = (
                db.query(models.Product)
                .order_by(models.Product.last_updated.desc())
                .limit(50)
                .all()
            )
            if not rows:
                self.warm_live_catalog_if_empty(db)
                rows = (
                    db.query(models.Product)
                    .order_by(models.Product.last_updated.desc())
                    .limit(50)
                    .all()
                )
            return [self._product_to_dict(r) for r in rows]
        return []

    def search_catalog_fast(
        self, intent: IntentSchema, max_results: int = 6, db=None
    ) -> List[Dict[str, Any]]:
        """Query indexed SQLite catalog only when fresh, exact brand/model matches exist; otherwise hit live stores."""
        if db is not None:
            from .. import models
            from datetime import timedelta
            db_q = db.query(models.Product)
            if intent.category:
                norm_cat = self._normalise_category(intent.category)
                db_q = db_q.filter(models.Product.category == norm_cat)
            if intent.budget:
                db_q = db_q.filter(models.Product.price <= float(intent.budget) * 1.15)
            rows = db_q.order_by(models.Product.last_updated.desc()).limit(120).all()
            if rows:
                cutoff = datetime.now(timezone.utc) - timedelta(minutes=20)
                fresh_rows = []
                for r in rows:
                    lu = r.last_updated
                    if lu is not None:
                        if lu.tzinfo is None:
                            lu = lu.replace(tzinfo=timezone.utc)
                        if lu >= cutoff:
                            fresh_rows.append(r)
                if fresh_rows:
                    catalog = [self._product_to_dict(r) for r in fresh_rows]
                    filtered = self._filter_products(intent, catalog)
                    _, model_nums, _ = self._extract_query_terms(intent)
                    has_exact_model = (not model_nums) or any(p.get("_model_hits", 0) > 0 for p in filtered)
                    if filtered and has_exact_model and (len(filtered) >= min(2, max_results) or intent.brands or model_nums):
                        return filtered[:max_results]
        return self.search_products(intent, max_results=max_results, db=db)

    def search_products(
        self, intent: IntentSchema, max_results: int = 10,
        db=None,
    ) -> List[Dict[str, Any]]:
        # Handle "X vs Y" comparisons by fetching each side separately and interleaving results
        raw_q = (intent.corrected_query or intent.raw_query or "").strip()
        if re.search(r"\b(?:vs|versus)\b", raw_q, re.I) and len(intent.brands or []) >= 2:
            from .watsonx_service import watsonx_service
            sides = [s.strip() for s in re.split(r"\b(?:vs|versus)\b", raw_q, maxsplit=1, flags=re.I) if s.strip()]
            if len(sides) == 2:
                per_side = max(2, (max_results + 1) // 2)
                side_lists = []
                for side_q in sides:
                    side_intent_dict = watsonx_service._demo_intent(side_q)
                    if intent.budget and not side_intent_dict.get("budget"):
                        side_intent_dict["budget"] = intent.budget
                    if intent.category and not side_intent_dict.get("category"):
                        side_intent_dict["category"] = intent.category
                    side_intent = IntentSchema(**watsonx_service._normalise_intent(side_intent_dict))
                    side_lists.append(self.search_products(side_intent, max_results=per_side, db=db))
                interleaved: List[Dict[str, Any]] = []
                seen_ids: set[str] = set()
                for i in range(max(len(side_lists[0]), len(side_lists[1]))):
                    for lst in side_lists:
                        if i < len(lst) and lst[i]["id"] not in seen_ids:
                            seen_ids.add(lst[i]["id"])
                            interleaved.append(lst[i])
                if interleaved:
                    return interleaved[:max_results]

        retail_q = build_retail_query(intent.raw_query, intent.model_dump())
        norm_cat = self._normalise_category(intent.category) if intent.category else None
        live_items = search_all_live_stores(retail_q, limit_per_store=8, category=norm_cat)

        # Fallback to DB cache only if live network returns empty
        from_live = bool(live_items)
        if live_items:
            catalog = self._enrich_and_persist_products(live_items, intent, db=db)
        elif db is not None:
            catalog = self.list_all_products(db=db)
        else:
            catalog = []

        # Consensus category check when intent.category is None and no explicit brand filter was given
        effective_intent = intent
        if not norm_cat and not intent.brands and from_live and catalog:
            q_source = intent.corrected_query or intent.raw_query or ""
            q_toks = [t for t in re.findall(r"[a-z0-9]+", q_source.lower()) if len(t) > 2 and t not in _STOP_WORDS]
            cat_counts: Dict[str, int] = {}
            for p in catalog:
                pc = self._normalise_category(p.get("category") or "")
                if pc in ("electronics", "accessories", ""):
                    continue
                blob = f"{(p.get('product_name') or '').lower()} {(p.get('brand') or '').lower()} {pc}"
                if not q_toks or any(tok in blob for tok in q_toks):
                    cat_counts[pc] = cat_counts.get(pc, 0) + 1
            if cat_counts:
                top_cat, top_cnt = max(cat_counts.items(), key=lambda kv: kv[1])
                if top_cnt >= 2:
                    effective_intent = intent.model_copy(update={"category": top_cat})

        filtered = self._filter_products(effective_intent, catalog)
        # If live stores returned items for this exact query but strict category matching dropped all of them
        # (e.g. an unfamiliar category string from the LLM), fall back to keyword/budget relevance on live items.
        if not filtered and from_live and catalog:
            relaxed_intent = intent.model_copy(update={"category": None})
            filtered = self._filter_products(relaxed_intent, catalog)
            if norm_cat:
                if norm_cat != "accessories":
                    filtered = [p for p in filtered if self._normalise_category(p.get("category") or "") != "accessories"]
                min_floor = self._CATEGORY_MIN_PRICE.get(norm_cat)
                if min_floor and (not intent.budget or intent.budget >= min_floor):
                    filtered = [p for p in filtered if float(p.get("price") or 0) >= min_floor or float(p.get("price") or 0) == 0]
        # Targeted recovery if strict brand/category filtering dropped all noisy/accessory hits or live stores blipped
        if not filtered:
            fallback_q = None
            if intent.brands and intent.brands[0].lower() not in retail_q.lower():
                fallback_q = f"{intent.brands[0]} {retail_q}".strip()
            elif not from_live and retail_q:
                fallback_q = retail_q
            if fallback_q:
                retry_items = search_all_live_stores(fallback_q, limit_per_store=8, category=norm_cat)
                if retry_items:
                    catalog = self._enrich_and_persist_products(retry_items, intent, db=db)
                    from_live = True
                    filtered = self._filter_products(effective_intent, catalog)
                    if not filtered and norm_cat:
                        relaxed_intent = intent.model_copy(update={"category": None})
                        filtered = self._filter_products(relaxed_intent, catalog)
                        if norm_cat != "accessories":
                            filtered = [p for p in filtered if self._normalise_category(p.get("category") or "") != "accessories"]

        # Supplement with persisted live catalog rows ONLY if they match strict brand/anchor/model criteria
        if len(filtered) < max_results and db is not None:
            from .. import models
            seen_ids = {p["id"] for p in filtered}
            db_q = db.query(models.Product)
            sup_cat = self._normalise_category(effective_intent.category) if effective_intent.category else None
            if sup_cat:
                db_q = db_q.filter(models.Product.category == sup_cat)
            db_candidates = [
                self._product_to_dict(r)
                for r in db_q.order_by(models.Product.last_updated.desc()).limit(100).all()
                if r.id not in seen_ids
            ]
            if db_candidates:
                db_filtered = self._filter_products(effective_intent, db_candidates)
                if any(p.get("_model_hits", 0) > 0 for p in filtered):
                    db_filtered = [p for p in db_filtered if p.get("_model_hits", 0) > 0]
                if db_filtered:
                    filtered.extend(db_filtered)
                    filtered.sort(key=lambda x: x.get("_score", 0), reverse=True)
        return filtered[:max_results]

    def _extract_query_terms(self, intent: IntentSchema) -> tuple[List[str], List[str], List[str]]:
        """Split budget-stripped query into (anchor_tokens, model_numbers, modifier_tokens)."""
        q_raw = (intent.corrected_query or intent.raw_query or "").strip().lower()
        # Strip currency & budget phrases so budget numbers (e.g. 70000) never look like model numbers
        cleaned = re.sub(r"(?:under|below|within|above|over|upto|budget)?\s*(?:₹|rs\.?|inr)\s*\d[\d,]*(?:\.\d+)?\s*(?:k|lakh|lac)?\b", " ", q_raw, flags=re.I)
        cleaned = re.sub(r"(?:under|below|within|upto|budget)?\s*\b\d[\d,]*(?:\.\d+)?\s*(?:k|lakh|lac)\b", " ", cleaned, flags=re.I)
        cleaned = re.sub(r"(?:under|below|within|upto|budget)\s+\d[\d,]*", " ", cleaned, flags=re.I)

        raw_tokens = list(dict.fromkeys(re.findall(r"[a-z0-9]+", cleaned)))
        anchors: List[str] = []
        model_numbers: List[str] = []
        modifiers: List[str] = []

        for tok in raw_tokens:
            if tok in _STOP_WORDS or tok in self._GENERIC_CATEGORY_WORDS:
                continue
            if tok.isdigit():
                # 1-3 digit model numbers (e.g. 17, 16, 15, 13, 5, 40); ignore long stray prices
                if 1 <= len(tok) <= 3:
                    model_numbers.append(tok)
                continue
            if tok in self._MODIFIER_TOKENS:
                modifiers.append(tok)
                continue
            if any(ch.isdigit() for ch in tok):
                # Alphanumeric model codes (e.g. s24, s26, m3, m4, 1000xm5, xm5, k2, 3s)
                if not re.fullmatch(r"\d+(?:gb|tb|mp|mah|hz|w)", tok):
                    model_numbers.append(tok)
                    anchors.append(tok)
                continue
            if len(tok) >= 2:
                anchors.append(tok)
        return anchors, model_numbers, modifiers

    def _matches_requested_brand(self, intent_brands: List[str], brand_l: str, prod_name_l: str, prod_words: set[str]) -> bool:
        if not intent_brands:
            return True
        for req_b in intent_brands:
            rb = req_b.lower().strip()
            if not rb:
                continue
            aliases = self._BRAND_ALIASES.get(rb, {rb}) | {rb}
            if brand_l == rb or any(a in prod_words for a in aliases):
                return True
            if len(rb) >= 3 and re.search(rf"\b{re.escape(rb)}\b", f"{brand_l} {prod_name_l}"):
                return True
        return False

    def _filter_products(
        self, intent: IntentSchema, catalog: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        results = []
        category = self._normalise_category(intent.category) if intent.category else None
        anchors, model_numbers, modifiers = self._extract_query_terms(intent)
        # Drop pure brand words from anchors only if we still have non-brand anchors; keep full list for scoring
        req_brand_tokens = set()
        for b in (intent.brands or []):
            req_brand_tokens.add(b.lower())
            req_brand_tokens |= self._BRAND_ALIASES.get(b.lower(), set())

        for product in catalog:
            score = 0.0
            prod_cat = self._normalise_category(product.get("category") or "")
            prod_name_l = (product.get("product_name") or "").lower()
            brand_l = (product.get("brand") or "").lower()
            name_brand_blob = f"{prod_name_l} {brand_l}"
            prod_words = set(re.findall(r"[a-z0-9]+", name_brand_blob))
            prod_compact = re.sub(r"[^a-z0-9]", "", name_brand_blob)

            # Strict brand enforcement when user specified or implied a brand (e.g. iPhone -> Apple)
            brand_matched = bool(intent.brands) and self._matches_requested_brand(
                intent.brands, brand_l, prod_name_l, prod_words
            )
            if intent.brands and not brand_matched:
                continue

            # Exact word / compact-alnum anchor matching (never match category tag substrings like "phone" in "smartphone")
            anchor_hits = 0
            for tok in anchors:
                if tok in prod_words or (len(tok) >= 4 and tok in prod_compact):
                    score += 24
                    anchor_hits += 1
                elif len(tok) >= 5 and any(SequenceMatcher(None, tok, w).ratio() >= 0.82 for w in prod_words if len(w) >= 4):
                    score += 14
                    anchor_hits += 1

            # Require anchor token match when query names specific product/line/model terms
            if anchors and anchor_hits == 0:
                continue

            # Model number & modifier precision scoring
            model_hits = 0
            model_penalty = 0.0
            for m in model_numbers:
                if m in prod_words or (len(m) >= 3 and m in prod_compact):
                    score += 55
                    model_hits += 1
                elif m.isdigit() and 10 <= int(m) <= 29:
                    # Competing generation number (e.g. user asked iPhone 17, item is iPhone 15/16)
                    if any(w.isdigit() and 10 <= int(w) <= 29 and w != m for w in prod_words):
                        model_penalty += 45.0
                elif re.fullmatch(r"s2\d", m):
                    if any(re.fullmatch(r"s2\d", w) and w != m for w in prod_words):
                        model_penalty += 35.0
            score -= model_penalty

            mod_hits = 0
            for mod in modifiers:
                if mod in prod_words:
                    score += 22
                    mod_hits += 1
                elif mod in ("pro", "max", "ultra", "mini", "air", "plus"):
                    score -= 10
            # Slightly prefer exact variant (e.g. "iPhone 17 Pro" over "iPhone 17 Pro Max" when user didn't ask "Max")
            for extra_tier in ("max", "ultra", "plus", "mini"):
                if extra_tier in prod_words and extra_tier not in modifiers:
                    score -= 6

            if category:
                if prod_cat == "accessories" and category != "accessories":
                    continue
                if prod_cat == category or (category in prod_name_l and prod_cat in ("electronics", category)):
                    score += 35
                elif prod_cat == "electronics" and category not in ("laptop", "smartphone", "tablet", "television", "headphones", "smartwatch"):
                    if anchor_hits > 0 or brand_matched:
                        score += 15
                    else:
                        continue
                else:
                    continue
                min_floor = self._CATEGORY_MIN_PRICE.get(category)
                price_val = float(product.get("price") or 0)
                if min_floor and price_val > 0 and (not intent.budget or intent.budget >= min_floor) and price_val < min_floor:
                    continue
            else:
                if (anchors or model_numbers) and anchor_hits == 0 and model_hits == 0 and not brand_matched:
                    continue
                score += 5

            # Budget filter (strictly prefer <= budget; tolerate up to +15% only with penalty)
            if intent.budget and product.get("price"):
                p_price = float(product["price"])
                if p_price > intent.budget * 1.15:
                    continue
                if p_price <= intent.budget:
                    score += 24
                else:
                    score -= 22

            # Smart hardware intelligence for laptops & heavy compute workloads
            specs_blob = f"{prod_name_l} {product.get('specifications', {})}".lower()
            heavy_uc = any(u.lower() in {"ai/ml", "machine learning", "gaming", "video editing", "coding"} for u in (intent.use_cases or []))
            if category == "laptop" or heavy_uc:
                if any(w in specs_blob for w in ["16gb", "16 gb", "24gb", "24 gb", "32gb", "32 gb"]):
                    score += 22
                elif any(w in specs_blob for w in ["8gb", "8 gb"]) and heavy_uc:
                    score -= 6
                if any(w in specs_blob for w in ["ultra 7", "ultra 5", "ryzen 7", "core i7", "apple m3", "apple m4", "apple m5", "m3 pro", "rtx"]):
                    score += 20
                elif any(w in specs_blob for w in ["ryzen 5", "core i5", "core 5"]):
                    score += 14
                elif any(w in specs_blob for w in ["celeron", "pentium", "n4020", "n4100", "n4500", "athlon"]):
                    score -= 28 if (heavy_uc or (intent.budget or 0) >= 35000) else 8

            # Brand match
            if brand_matched:
                score += 30

            # RAM spec match
            if intent.specifications.get("ram"):
                req_num = str(intent.specifications["ram"]).replace("GB", "").replace("+", "").strip()
                prod_ram = str(product.get("specifications", {}).get("ram", "")) + " " + product.get("product_name", "")
                if req_num and req_num in prod_ram:
                    score += 15

            # Use case keywords in product specs/name
            for uc in intent.use_cases:
                uc_lower = uc.lower()
                prod_text = (str(product.get("specifications", {})) + " " + prod_name_l).lower()
                if uc_lower in prod_text:
                    score += 8

            score += (product.get("rating") or 0) * 4
            if intent.budget and product.get("price") and product["price"] <= intent.budget:
                score += 10

            # Normalized 0..100 query relevance score for recommendation_service
            total_terms = max(1, len(anchors) + len(model_numbers) + len(modifiers) + (1 if intent.brands else 0))
            matched_terms = anchor_hits + model_hits + mod_hits + (1 if brand_matched else 0)
            rel_score = min(100.0, max(10.0, (matched_terms / total_terms) * 100.0 - model_penalty))

            product_copy = product.copy()
            product_copy["_score"] = score
            product_copy["_model_hits"] = model_hits
            product_copy["_relevance_score"] = round(rel_score, 1)
            results.append(product_copy)

        # If exact model-number matches exist (e.g. iPhone 17), drop mismatched older generations
        # For multi-brand comparisons (e.g. "iPhone 17 vs Samsung S24"), keep each brand's matches if one brand lacks exact model stock.
        if model_numbers and any(r.get("_model_hits", 0) > 0 for r in results):
            if len(intent.brands or []) < 2:
                results = [r for r in results if r.get("_model_hits", 0) > 0]
            else:
                brands_with_exact = {
                    (r.get("brand") or "").lower()
                    for r in results if r.get("_model_hits", 0) > 0
                }
                results = [
                    r for r in results
                    if r.get("_model_hits", 0) > 0 or (r.get("brand") or "").lower() not in brands_with_exact
                ]

        results.sort(key=lambda x: x.get("_score", 0), reverse=True)
        return results

    def get_product_by_id(self, product_id: str, db=None) -> Optional[Dict[str, Any]]:
        if db is not None:
            from .. import models
            row = db.query(models.Product).filter(models.Product.id == product_id).first()
            if row:
                return self._product_to_dict(row)
        return None

    def get_cross_store_prices(self, product: Dict[str, Any], db=None, use_cache: bool = True) -> Dict[str, Any]:
        """Fetch live multi-store prices & direct product URLs across Indian shopping sites (with 2-min SQLite cache)."""
        external_check_links = build_external_store_links(product.get("product_name", "product"))

        if use_cache and db is not None:
            from .. import models
            cached_rows = (
                db.query(models.StoreListing)
                .filter(models.StoreListing.product_id == product["id"])
                .all()
            )
            if cached_rows:
                newest = max((r.fetched_at for r in cached_rows if r.fetched_at), default=None)
                if newest is not None:
                    if newest.tzinfo is None:
                        newest = newest.replace(tzinfo=timezone.utc)
                    age_sec = (datetime.now(timezone.utc) - newest).total_seconds()
                    if age_sec < 120:
                        stores = [
                            {
                                "store_name": r.store_name,
                                "store_url": r.store_url,
                                "matched_title": product.get("product_name"),
                                "listed_price": r.listed_price,
                                "shipping_fee": r.shipping_fee or 0.0,
                                "instant_discount": r.instant_discount or 0.0,
                                "effective_price": r.effective_price,
                                "currency": r.currency or "INR",
                                "in_stock": bool(r.in_stock),
                                "seller_rating": r.seller_rating or 4.5,
                                "delivery_estimate": r.delivery_estimate or "2-4 days",
                                "badge": r.badge,
                                "is_live": True,
                            }
                            for r in cached_rows
                        ]
                        stores.sort(key=lambda s: (not s["in_stock"], s["effective_price"]))
                        lowest = stores[0]["effective_price"]
                        highest = max(s["effective_price"] for s in stores)
                        for s in stores:
                            s["price_diff_from_lowest"] = round(s["effective_price"] - lowest, 2)
                        return {
                            "product_id": product["id"],
                            "product_name": product["product_name"],
                            "lowest_price": round(lowest, 2),
                            "highest_price": round(highest, 2),
                            "max_savings": round(max(0.0, highest - lowest), 2),
                            "best_store": stores[0]["store_name"],
                            "currency": product.get("currency", "INR"),
                            "stores": stores,
                            "external_links": external_check_links,
                            "demo_mode": False,
                        }

        payload = fetch_live_cross_store_offers(product)
        if db is not None and payload.get("stores"):
            from .. import models
            db.query(models.StoreListing).filter(
                models.StoreListing.product_id == product["id"]
            ).delete()
            for item in payload["stores"]:
                db.add(models.StoreListing(
                    id=str(uuid.uuid4()),
                    product_id=product["id"],
                    store_name=item["store_name"],
                    store_url=item["store_url"],
                    listed_price=item["listed_price"],
                    shipping_fee=item.get("shipping_fee", 0.0),
                    instant_discount=item.get("instant_discount", 0.0),
                    effective_price=item["effective_price"],
                    currency=item.get("currency", "INR"),
                    in_stock=item.get("in_stock", True),
                    seller_rating=item.get("seller_rating", 4.5),
                    delivery_estimate=item.get("delivery_estimate", "2-4 days"),
                    badge=item.get("badge"),
                    fetched_at=datetime.now(timezone.utc),
                ))
            db.commit()
        return payload

    def get_product_reviews(self, product: Dict[str, Any], db=None) -> List[Dict[str, Any]]:
        """Retrieve stored/live customer reviews, or an honest attribute-backed summary if none are written yet."""
        if db is not None:
            from .. import models
            rows = db.query(models.Review).filter(models.Review.product_id == product["id"]).all()
            if rows:
                return [
                    {
                        "id": r.id,
                        "reviewer_name": r.reviewer_name,
                        "rating": r.rating,
                        "title": r.title,
                        "body": r.body,
                        "date": r.date,
                        "verified_purchase": r.verified_purchase,
                        "helpful_votes": r.helpful_votes,
                    }
                    for r in rows
                ]
            # Attempt live public review extraction if product page supports it
            live_revs = fetch_live_reviews(product.get("source_url") or "")
            if live_revs:
                for lr in live_revs:
                    db.add(models.Review(
                        id=lr["id"],
                        product_id=product["id"],
                        reviewer_name=lr["reviewer_name"],
                        rating=lr["rating"],
                        title=lr["title"],
                        body=lr["body"],
                        date=lr["date"],
                        verified_purchase=lr["verified_purchase"],
                        helpful_votes=lr["helpful_votes"],
                    ))
                db.commit()
                return live_revs

        rating = float(product.get("rating") or 4.2)
        rev_count = int(product.get("review_count") or 0)
        specs = product.get("specifications") or {}
        spec_pros = [f"{str(k).upper()}: {v}" for k, v in list(specs.items())[:3] if v]
        source = product.get("source") or "Live Store"

        if rev_count > 0 or rating:
            return [
                {
                    "id": str(uuid.uuid4()),
                    "reviewer_name": f"{source} Verified Rating Summary",
                    "rating": rating,
                    "title": f"Customer rating {rating}/5 ({rev_count} reviews) on {source}",
                    "body": f"Store rating {rating}/5 across {rev_count} buyer ratings on {source}.",
                    "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    "verified_purchase": rev_count > 0,
                    "helpful_votes": rev_count,
                    "source": source,
                    "_aggregate_only": True,
                    "_spec_pros": spec_pros,
                }
            ]
        return []

    def generate_price_history(
        self, product: Dict[str, Any], days: int = 30, db=None
    ) -> List[Dict[str, Any]]:
        """Return real observed price snapshots stored in SQLite (plus current live price)."""
        history: List[Dict[str, Any]] = []
        if db is not None:
            from .. import models
            rows = (
                db.query(models.PriceHistory)
                .filter(models.PriceHistory.product_id == product["id"])
                .order_by(models.PriceHistory.recorded_at.asc())
                .all()
            )
            for r in rows[-days:]:
                history.append({
                    "date": r.recorded_at.strftime("%Y-%m-%d") if r.recorded_at else datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    "price": float(r.price),
                    "source": r.source or product.get("source") or "Live Store",
                })
        if not history and product.get("price"):
            history.append({
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "price": float(product["price"]),
                "source": product.get("source") or "Live Store",
            })
        return history

    def calculate_value_score(self, product: Dict[str, Any], intent: IntentSchema) -> float:
        score = 50.0
        rev_count = int(product.get("review_count") or 0)
        if product.get("rating"):
            eff_rating = float(product["rating"]) if rev_count > 0 else min(float(product["rating"]), 3.8)
            score += (eff_rating - 3.0) * 10.0
        if intent.budget and product.get("price"):
            ratio = float(product["price"]) / float(intent.budget)
            if ratio <= 0.75:
                score += 14 if rev_count > 0 else 4
            elif ratio <= 0.90:
                score += 12
            elif ratio <= 1.0:
                score += 7
        discount = float(product.get("discount") or 0)
        if 10 < discount <= 70:
            score += min(discount / 5.0, 10.0)
        elif discount >= 85:
            score -= 12.0
        if product.get("review_trust_score") and float(product["review_trust_score"]) >= 85:
            score += 5
        return round(min(100.0, max(0.0, score)), 1)

    def calculate_sustainability_scores(self, product: Dict[str, Any]) -> Dict[str, float]:
        s = product.get("sustainability") or {}
        cat = (product.get("category") or "").lower()
        brand = (product.get("brand") or "").lower()
        specs_blob = f"{product.get('product_name', '')} {product.get('specifications', {})}".lower()

        # Energy efficiency from real CPU/display/storage architecture + explicit tags
        energy = 54.0
        if s.get("energy_star") or "vero" in specs_blob:
            energy += 20.0
        if any(w in specs_blob for w in ["apple m3", "apple m4", "apple m5", "apple m6", "snapdragon"]):
            energy += 22.0
        elif any(w in specs_blob for w in ["ultra 5", "ultra 7", "ryzen 5", "ryzen 7", "7530u", "7730u", "7520u", "1305u"]):
            energy += 15.0
        if "ssd" in specs_blob or "nvme" in specs_blob or "ufs" in specs_blob:
            energy += 10.0
        if "oled" in specs_blob or "amoled" in specs_blob:
            energy += 6.0

        # Repairability from product category & modularity cues
        repairability = 55.0
        if cat == "laptop":
            if "macbook" in specs_blob:
                repairability = 52.0  # tightly integrated unibody
            elif any(w in specs_blob for w in ["thinkpad", "inspiron", "pavilion", "victus", "aspire", "ideapad", "vivobook", "15-fc", "255 g"]):
                repairability = 74.0  # replaceable SSD/battery/RAM access
            else:
                repairability = 68.0
        elif cat == "headphones":
            repairability = 38.0 if any(w in specs_blob for w in ["earbud", "tws", "airpod"]) else 58.0
        elif cat == "smartphone":
            repairability = 56.0
        elif cat == "home_appliance":
            repairability = 72.0

        # Materials & recyclability from chassis/brand commitments
        materials = 52.0
        recyclability = 58.0
        if s.get("recycled_materials") or s.get("recycled_aluminum") or "vero" in specs_blob:
            materials += 26.0
            recyclability += 20.0
        elif any(w in specs_blob for w in ["aluminum", "aluminium", "metal", "macbook", "xps", "zenbook", "envy", "galaxy book"]):
            materials += 20.0
            recyclability += 18.0
        if s.get("epeat_certified") or brand in ("apple", "dell", "hp", "lenovo"):
            recyclability += 14.0
        if s.get("epeat_certified"):
            recyclability += 10.0

        packaging = 78.0 if (brand in ("apple", "dell") or s.get("carbon_neutral_shipping") or "vero" in specs_blob) else 62.0
        lifespan = 78.0 if ("ssd" in specs_blob or "512" in specs_blob or "macbook" in specs_blob or "thinkpad" in specs_blob) else 66.0

        energy = round(min(96.0, energy), 1)
        materials = round(min(95.0, materials), 1)
        recyclability = round(min(95.0, recyclability), 1)
        repairability = round(min(95.0, repairability), 1)
        overall = round(min(96.0, (energy * 0.28 + recyclability * 0.24 + repairability * 0.22 + materials * 0.16 + lifespan * 0.10)), 1)

        return {
            "overall_score": overall,
            "energy_efficiency_score": energy,
            "repairability_score": repairability,
            "recyclability_score": recyclability,
            "materials_score": materials,
            "packaging_score": packaging,
            "lifespan_score": lifespan,
        }

    def get_sustainability_evidence(self, product: Dict[str, Any]) -> List[str]:
        s = product.get("sustainability") or {}
        cat = (product.get("category") or "").lower()
        brand = (product.get("brand") or "").lower()
        specs_blob = f"{product.get('product_name', '')} {product.get('specifications', {})}".lower()
        evidence: List[str] = []

        if s.get("energy_star"):
            evidence.append("✓ Energy Star efficiency profile indicated")
        if s.get("epeat_certified"):
            evidence.append("✓ EPEAT electronics sustainability certified")
        if s.get("recycled_aluminum") or s.get("recycled_materials"):
            evidence.append("✓ Uses recycled chassis/enclosure materials")
        if any(w in specs_blob for w in ["apple m3", "apple m4", "apple m5", "apple m6", "snapdragon"]):
            evidence.append("✓ High-efficiency ARM silicon delivers strong performance per watt")
        elif any(w in specs_blob for w in ["ultra 5", "ultra 7", "ryzen 5", "ryzen 7", "7530u", "7730u", "7520u", "1305u"]):
            evidence.append("✓ Modern low-power processor architecture reduces idle energy draw")
        if "ssd" in specs_blob or "nvme" in specs_blob:
            evidence.append("✓ Solid-state NVMe/SSD storage consumes less power and lasts longer than HDD")
        if any(w in specs_blob for w in ["macbook", "xps", "zenbook", "aluminum", "aluminium", "galaxy book"]):
            evidence.append("✓ Recyclable aluminium/metal construction improves end-of-life recovery")
        if cat == "laptop" and any(w in specs_blob for w in ["inspiron", "thinkpad", "pavilion", "victus", "aspire", "ideapad", "vivobook", "15-fc"]):
            evidence.append("✓ Standard laptop form factor generally supports SSD & battery servicing")
        elif cat == "headphones" and any(w in specs_blob for w in ["earbud", "tws", "airpod"]):
            evidence.append("△ Compact sealed TWS earbuds have limited battery repairability")
        if brand in ("apple", "dell", "hp", "lenovo"):
            evidence.append(f"✓ {product.get('brand')} publishes corporate EPEAT/lifecycle & recyclable packaging standards")
        if not evidence:
            evidence.append("△ Inferred from product category; store listing omits formal eco-certifications")
        return evidence


product_service = ProductService()
