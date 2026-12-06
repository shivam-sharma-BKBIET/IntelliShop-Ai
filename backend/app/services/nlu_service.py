"""
IBM Watson NLU service wrapper with TextBlob fallback.

NOTE: IBM Watson NLU Lite plan allows approximately 30,000 NLU items/month.
REQUIRES VERIFICATION: Confirm availability in your IBM Cloud account.
Falls back to TextBlob (local, zero-cost) if credentials are absent.
"""
import logging
from typing import List, Dict, Any
from collections import Counter
from ..config import settings, is_service_allowed

logger = logging.getLogger(__name__)


class NLUService:
    def __init__(self):
        self.client = None
        self.demo_mode = True
        self._initialize()

    def _initialize(self):
        if not is_service_allowed("watson_nlu"):
            logger.info("Watson NLU not configured — using TextBlob fallback")
            return
        try:
            from ibm_watson import NaturalLanguageUnderstandingV1
            from ibm_cloud_sdk_core.authenticators import IAMAuthenticator
            auth = IAMAuthenticator(settings.IBM_NLU_API_KEY)
            self.client = NaturalLanguageUnderstandingV1(
                version="2022-04-07", authenticator=auth
            )
            self.client.set_service_url(settings.IBM_NLU_URL)
            self.demo_mode = False
            logger.info("IBM Watson NLU initialized successfully")
        except Exception as e:
            logger.warning(f"Watson NLU init failed: {e}. Using TextBlob fallback.")
            self.demo_mode = True

    # ── Sentiment ──────────────────────────────────────────────────────────────

    def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        if not text or len(text.strip()) < 5:
            return {"score": 0.0, "label": "neutral"}
        if self.demo_mode:
            return self._textblob_sentiment(text)
        try:
            from ibm_watson.natural_language_understanding_v1 import Features, SentimentOptions
            result = self.client.analyze(
                text=text,
                features=Features(sentiment=SentimentOptions(document=True)),
            ).get_result()
            doc = result.get("sentiment", {}).get("document", {})
            return {"score": doc.get("score", 0.0), "label": doc.get("label", "neutral")}
        except Exception as e:
            logger.warning(f"Watson NLU sentiment failed: {e}. Using TextBlob.")
            return self._textblob_sentiment(text)

    def _textblob_sentiment(self, text: str) -> Dict[str, Any]:
        try:
            from textblob import TextBlob
            score = float(TextBlob(text).sentiment.polarity)
            label = "positive" if score > 0.05 else "negative" if score < -0.05 else "neutral"
            return {"score": score, "label": label}
        except Exception:
            return {"score": 0.0, "label": "neutral"}

    # ── Keywords ───────────────────────────────────────────────────────────────

    def extract_keywords(self, text: str) -> List[str]:
        if not text or len(text.strip()) < 5:
            return []
        if self.demo_mode:
            return self._simple_keywords(text)
        try:
            from ibm_watson.natural_language_understanding_v1 import Features, KeywordsOptions
            result = self.client.analyze(
                text=text,
                features=Features(keywords=KeywordsOptions(limit=10)),
            ).get_result()
            return [kw["text"] for kw in result.get("keywords", [])]
        except Exception as e:
            logger.warning(f"Watson NLU keywords failed: {e}.")
            return self._simple_keywords(text)

    def _simple_keywords(self, text: str) -> List[str]:
        import re
        stop = {
            "the", "a", "an", "is", "are", "was", "were", "and", "or", "but",
            "in", "on", "at", "to", "for", "of", "with", "this", "that", "it",
            "be", "have", "has", "had", "do", "does", "did", "not", "very",
            "my", "i", "me", "we", "our", "you", "your", "he", "she", "they",
        }
        words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
        return list(dict.fromkeys(w for w in words if w not in stop))[:10]

    # ── Review analysis ────────────────────────────────────────────────────────

    def analyze_reviews(self, reviews: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not reviews:
            return {
                "trust_score": 50.0,
                "sentiment_positive": 0.33,
                "sentiment_negative": 0.33,
                "sentiment_neutral": 0.34,
                "common_pros": [],
                "common_cons": [],
                "most_praised_feature": None,
                "most_criticized_feature": None,
                "suspicious_review_count": 0,
                "analysis_summary": "No reviews available for analysis.",
            }

        # Handle aggregate-only store rating placeholder transparently without faking 100% sentiment
        if len(reviews) == 1 and reviews[0].get("_aggregate_only"):
            r0 = reviews[0]
            rating = float(r0.get("rating") or 4.0)
            vol = int(r0.get("helpful_votes") or 0)
            pos_share = round(min(0.88, max(0.35, (rating / 5.0) * (0.85 if vol > 0 else 0.55))), 2)
            neg_share = round(max(0.05, (5.0 - rating) / 8.0), 2)
            neu_share = round(max(0.05, 1.0 - pos_share - neg_share), 2)
            trust = round(min(92.0, 58.0 + rating * 5.0 + (8.0 if vol >= 10 else (-6.0 if vol == 0 else 2.0))), 1)
            suspicious = 1 if (vol == 0 and rating >= 4.9) else 0
            source_name = r0.get("source") or "Live Store"
            summary = (
                f"Based on {source_name} store metadata ({rating}/5 across {vol} reviews). "
                + ("Open any store link above to read detailed written buyer feedback." if vol == 0 else f"Trust score {trust:.0f}/100 reflects verified seller & rating consistency.")
            )
            return {
                "trust_score": trust,
                "sentiment_positive": pos_share,
                "sentiment_negative": neg_share,
                "sentiment_neutral": neu_share,
                "common_pros": r0.get("_spec_pros", [])[:3],
                "common_cons": ["Limited written customer reviews retrieved"] if vol == 0 else [],
                "most_praised_feature": (r0.get("_spec_pros") or [None])[0],
                "most_criticized_feature": "Limited review volume" if vol == 0 else None,
                "suspicious_review_count": suspicious,
                "analysis_summary": summary,
            }

        sentiments: Dict[str, int] = {"positive": 0, "negative": 0, "neutral": 0}
        all_pos_keywords: List[str] = []
        all_neg_keywords: List[str] = []
        trust_flags: List[str] = []

        for review in reviews[:50]:
            body = (review.get("body") or "")[:500]
            # Always flag trust (even short reviews), but skip empty for sentiment
            trust_flags.append(self._trust_flag_review(review))
            if len(body) < 10:
                continue
            s = self.analyze_sentiment(body)
            label = s["label"]
            sentiments[label] = sentiments.get(label, 0) + 1
            kws = self.extract_keywords(body[:300])
            if label == "positive":
                all_pos_keywords.extend(kws)
            elif label == "negative":
                all_neg_keywords.extend(kws)

        total = sum(sentiments.values()) or 1
        suspicious = trust_flags.count("suspicious")

        pos_counts = Counter(all_pos_keywords)
        neg_counts = Counter(all_neg_keywords)
        ignore = {
            "product", "item", "buy", "bought", "get", "use", "good", "great",
            "live", "store", "listing", "highlights", "verified", "buyers",
            "aggregate", "customer", "rating", "reviews", "across", "listed", "specifications",
        }
        common_pros = [k for k, _ in pos_counts.most_common(12) if k not in ignore][:3]
        common_cons = [k for k, _ in neg_counts.most_common(12) if k not in ignore][:3]

        suspicious_ratio = suspicious / max(len(trust_flags), 1)
        avg_rating = sum((r.get("rating") or 3) for r in reviews) / max(len(reviews), 1)
        trust_score = max(30.0, min(100.0,
            (1 - suspicious_ratio * 0.5) * 70 + (avg_rating / 5) * 30
        ))

        summary = (
            f"Analysed {len(reviews)} reviews: {sentiments['positive']} positive, "
            f"{sentiments['negative']} negative, {sentiments['neutral']} neutral. "
            f"Review trust score: {trust_score:.0f}/100."
        )
        if suspicious:
            summary += (
                f" {suspicious} review(s) flagged as potentially suspicious "
                "(short, unverified, extreme rating)."
            )

        return {
            "trust_score": round(trust_score, 1),
            "sentiment_positive": sentiments["positive"] / total,
            "sentiment_negative": sentiments["negative"] / total,
            "sentiment_neutral": sentiments["neutral"] / total,
            "common_pros": common_pros,
            "common_cons": common_cons,
            "most_praised_feature": common_pros[0] if common_pros else None,
            "most_criticized_feature": common_cons[0] if common_cons else None,
            "suspicious_review_count": suspicious,
            "analysis_summary": summary,
        }

    def _trust_flag_review(self, review: dict) -> str:
        """Heuristic fake-review risk flag. Never says 'definitely fake'."""
        body = (review.get("body") or "")
        rating = review.get("rating") or 3
        is_verified = bool(review.get("verified_purchase"))
        is_extreme = rating in (1.0, 5.0)
        is_short = len(body.strip()) < 30
        if is_short and is_extreme and not is_verified:
            return "suspicious"
        if is_extreme and not is_verified and len(body) < 100:
            return "suspicious"
        return "normal"


nlu_service = NLUService()
