"""
Recommendation engine — combines scoring, ranking, buy/wait logic.
"""
import uuid
import logging
from typing import List, Optional
from ..schemas import (
    IntentSchema, ProductRecommendation, ProductSchema,
    RecommendationExplanation, BuyRecommendation, TrendIndicator,
)
from .product_service import product_service
from .watsonx_service import watsonx_service

logger = logging.getLogger(__name__)


def _trend_indicator(score: float) -> TrendIndicator:
    if score >= 80:
        return TrendIndicator.TRENDING
    if score >= 60:
        return TrendIndicator.RISING
    if score >= 40:
        return TrendIndicator.STABLE
    return TrendIndicator.DECLINING


def _buy_recommendation(
    product: dict, intent: IntentSchema
) -> tuple[BuyRecommendation, float, str]:
    price = product.get("price") or 0
    budget = intent.budget
    rating = product.get("rating") or 0
    discount = product.get("discount") or 0
    trust = product.get("review_trust_score") or 70
    trend = product.get("trend_score") or 50

    rating_ok = rating >= 4.0
    trust_ok = trust >= 70
    budget_ok = not budget or price <= budget
    good_deal = 10 <= discount <= 70
    trending = trend >= 70

    if rating_ok and trust_ok and budget_ok and (good_deal or trending):
        return (
            BuyRecommendation.BUY_NOW, 0.88,
            "Strong rating, trusted reviews, within budget with a good deal",
        )
    if rating_ok and trust_ok and budget_ok:
        return (
            BuyRecommendation.BUY_NOW, 0.75,
            "Good rating and trusted reviews, fits your budget",
        )
    if budget and price > budget * 1.2:
        target = int(budget * 0.95)
        return (
            BuyRecommendation.BUY_BELOW, 0.65,
            f"Price is above budget — consider waiting for ₹{target:,}",
        )
    if trending and discount < 5:
        return (
            BuyRecommendation.WAIT, 0.60,
            "Product is trending — a promotional discount may follow soon",
        )
    return (
        BuyRecommendation.MONITOR, 0.55,
        "Monitor this product for a better price or deal",
    )


def _assign_label(rank: int, product: dict, intent: IntentSchema) -> Optional[str]:
    if rank == 1:
        return "BEST OVERALL"
    if rank == 2:
        if intent.budget and product.get("price") and product["price"] <= intent.budget * 0.75:
            return "BEST BUDGET"
        return "RUNNER-UP"
    s = product.get("sustainability") or {}
    if s and product.get("review_trust_score", 0) >= 88:
        return "ECO CHOICE"
    return None


class RecommendationService:
    def generate_recommendations(
        self, intent: IntentSchema, max_results: int = 5, db=None
    ) -> List[ProductRecommendation]:
        products = product_service.search_catalog_fast(intent, max_results=max_results * 2, db=db)
        if not products:
            return []

        scored = []
        for product in products:
            value_score = product_service.calculate_value_score(product, intent)
            trend_score = float(product.get("trend_score") or 50)
            pref_match = self._preference_match(product, intent)
            spec_match = self._spec_match(product, intent)
            rev_count = int(product.get("review_count") or 0)
            rating = float(product.get("rating") or 0)
            # Zero-review listings cannot score artificially high on quality purely from a 5.0 unverified default
            effective_rating = rating if rev_count > 0 else min(rating, 3.6)
            credibility_bonus = 6.0 if rev_count >= 10 else (3.0 if rev_count >= 1 else -4.0)
            quality_score = round(
                max(20.0, min(100.0, effective_rating * 10 + (product.get("review_trust_score") or 50) * 0.35 + credibility_bonus)),
                1,
            )
            # Priority weighting
            w_pref, w_spec, w_val, w_qual = 0.30, 0.25, 0.25, 0.20
            if "price" in intent.priorities:
                w_val = 0.40; w_pref = 0.25; w_spec = 0.20; w_qual = 0.15
            if "performance" in intent.priorities:
                w_spec = 0.35; w_qual = 0.30; w_val = 0.20; w_pref = 0.15
            if intent.brands or product.get("_relevance_score") is not None:
                # Prioritize query/brand/model relevance when the user searched a specific product or brand
                w_pref = max(w_pref, 0.42)
                w_val = min(w_val, 0.22)
                w_spec = min(w_spec, 0.20)
                w_qual = round(1.0 - w_pref - w_val - w_spec, 2)

            final_score = round(
                pref_match * w_pref + spec_match * w_spec
                + value_score * w_val + quality_score * w_qual,
                1,
            )
            buy_rec, confidence, reason = _buy_recommendation(product, intent)
            product["value_score"] = value_score
            product["trend_score"] = trend_score
            scored.append({
                "product": product,
                "final_score": final_score,
                "_search_score": float(product.get("_score") or 0.0),
                "preference_match": round(pref_match, 1),
                "spec_match": round(spec_match, 1),
                "value_score": round(value_score, 1),
                "quality_score": quality_score,
                "buy_recommendation": buy_rec,
                "buy_confidence": confidence,
                "buy_reason": reason,
                "trend_score": trend_score,
            })

        scored.sort(key=lambda x: (x["final_score"], x["_search_score"]), reverse=True)
        recommendations = []
        for rank, item in enumerate(scored[:max_results], start=1):
            p = item["product"]
            if not p.get("id"):
                p["id"] = str(uuid.uuid4())
            label = _assign_label(rank, p, intent)
            # Build clean ProductSchema dict (strip internal keys)
            p_clean = {k: v for k, v in p.items() if not k.startswith("_")}
            # Use instant grounded multi-factor reasoning to keep Search & Recommend under ~2.5s
            explanation_raw = watsonx_service._demo_explanation(p, intent.model_dump())
            explanation = RecommendationExplanation(
                why=explanation_raw.get("why", []),
                trade_offs=explanation_raw.get("trade_offs", []),
                confidence=float(explanation_raw.get("confidence", 0.0)),
                evidence=explanation_raw.get("evidence", []),
            )
            rec = ProductRecommendation(
                product=ProductSchema(**p_clean),
                rank=rank,
                final_score=item["final_score"],
                preference_match=item["preference_match"],
                spec_match=item["spec_match"],
                value_score=item["value_score"],
                quality_score=item["quality_score"],
                buy_recommendation=item["buy_recommendation"],
                buy_confidence=item["buy_confidence"],
                buy_reason=item["buy_reason"],
                explanation=explanation,
                trend_indicator=_trend_indicator(item["trend_score"]),
                label=label,
            )
            recommendations.append(rec)
        return recommendations

    def _preference_match(self, product: dict, intent: IntentSchema) -> float:
        rel_score = product.get("_relevance_score")
        if rel_score is not None:
            score = float(rel_score) * 0.65 + 25.0
        else:
            score = 45.0
        if intent.brands:
            prod_brand = (product.get("brand") or "").lower()
            prod_name = (product.get("product_name") or "").lower()
            if any(b.lower() == prod_brand or b.lower() in prod_name for b in intent.brands):
                score = max(score, 85.0)
        if intent.sustainability_preference and product.get("sustainability"):
            score += 8
        if "battery" in intent.priorities:
            batt = str(product.get("specifications", {}).get("battery", ""))
            if batt:
                score += 5
        return round(min(100.0, max(10.0, score)), 1)

    def _spec_match(self, product: dict, intent: IntentSchema) -> float:
        specs = product.get("specifications") or {}
        blob = f"{product.get('product_name', '')} {specs}".lower()
        score = 62.0

        # Hardware compute intelligence for laptops & performance/AI/gaming use-cases
        heavy_uc = any(u.lower() in {"ai/ml", "machine learning", "gaming", "video editing", "coding"} for u in (intent.use_cases or []))
        if (product.get("category") == "laptop") or heavy_uc:
            if any(w in blob for w in ["16gb", "16 gb", "24gb", "24 gb", "32gb", "32 gb"]):
                score += 18.0
            elif any(w in blob for w in ["8gb", "8 gb"]):
                score += 4.0 if not heavy_uc else -8.0
            elif any(w in blob for w in ["4gb", "4 gb"]):
                score -= 18.0

            if any(w in blob for w in ["ultra 7", "ultra 5", "ryzen 7", "core i7", "apple m3", "apple m4", "apple m5", "m3 pro", "m5 pro", "rtx"]):
                score += 18.0
            elif any(w in blob for w in ["ryzen 5", "core i5", "core 5"]):
                score += 14.0
            elif any(w in blob for w in ["ryzen 3", "core i3", "core 3"]):
                score += 4.0 if not heavy_uc else -6.0
            elif any(w in blob for w in ["celeron", "pentium", "n4020", "n4100", "n4500", "athlon"]):
                score -= 28.0 if (heavy_uc or (intent.budget or 0) >= 35000) else 8.0

        if intent.specifications:
            matches = 0
            total = len(intent.specifications)
            for key, value in intent.specifications.items():
                prod_val = str(specs.get(key, specs.get(key.upper(), ""))).lower() + " " + blob
                req_val = str(value).lower().replace("gb", "").replace("+", "").replace(" ", "")
                if req_val and req_val in prod_val.replace(" ", ""):
                    matches += 1
            spec_ratio = (matches / total) * 100.0 if total else score
            score = (score * 0.55) + (spec_ratio * 0.45)

        return round(min(100.0, max(10.0, score)), 1)


recommendation_service = RecommendationService()
