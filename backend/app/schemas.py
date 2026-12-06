from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class BuyRecommendation(str, Enum):
    BUY_NOW = "BUY_NOW"
    WAIT = "WAIT"
    MONITOR = "MONITOR"
    BUY_BELOW = "BUY_BELOW"


class TrendIndicator(str, Enum):
    TRENDING = "TRENDING"
    RISING = "RISING"
    STABLE = "STABLE"
    DECLINING = "DECLINING"


class SearchMode(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    VOICE = "voice"


# ── Request schemas ────────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    filters: Optional[Dict[str, Any]] = None
    max_results: int = Field(default=10, ge=1, le=20)


class CompareRequest(BaseModel):
    product_ids: List[str] = Field(..., min_length=2, max_length=5)


class RecommendRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    preferences: Optional[Dict[str, Any]] = None
    max_results: int = Field(default=5, ge=1, le=10)


class PriceAlertCreate(BaseModel):
    product_id: str
    target_price: float = Field(..., gt=0)
    currency: str = Field(default="INR")


class ShoppingListCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    items: List[Dict[str, Any]] = Field(default_factory=list)


class ShoppingListUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    items: Optional[List[Dict[str, Any]]] = None


class ChatMessage(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=100)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class PreferencesUpdate(BaseModel):
    priorities: Optional[List[str]] = None
    budget: Optional[float] = None
    currency: Optional[str] = None
    sustainability_preference: Optional[bool] = None
    preferred_brands: Optional[List[str]] = None
    excluded_brands: Optional[List[str]] = None


# ── Response schemas ───────────────────────────────────────────────────────────

class ProductSchema(BaseModel):
    id: str = Field(default="")
    product_name: str
    brand: Optional[str] = None
    category: Optional[str] = None
    source: Optional[str] = None
    source_url: Optional[str] = None
    price: Optional[float] = None
    currency: str = "INR"
    original_price: Optional[float] = None
    discount: Optional[float] = None
    rating: Optional[float] = None
    review_count: Optional[int] = None
    availability: Optional[str] = None
    specifications: Dict[str, Any] = Field(default_factory=dict)
    seller: Dict[str, Any] = Field(default_factory=dict)
    shipping: Dict[str, Any] = Field(default_factory=dict)
    return_policy: Dict[str, Any] = Field(default_factory=dict)
    sustainability: Dict[str, Any] = Field(default_factory=dict)
    review_trust_score: Optional[float] = None
    value_score: Optional[float] = None
    trend_score: Optional[float] = None
    data_confidence: Optional[float] = None
    last_updated: Optional[datetime] = None

    model_config = {"from_attributes": True}


class IntentSchema(BaseModel):
    category: Optional[str] = None
    budget: Optional[float] = None
    currency: str = "INR"
    brands: List[str] = Field(default_factory=list)
    specifications: Dict[str, Any] = Field(default_factory=dict)
    use_cases: List[str] = Field(default_factory=list)
    priorities: List[str] = Field(default_factory=list)
    urgency: Optional[str] = "normal"
    sustainability_preference: bool = False
    raw_query: str = ""
    corrected_query: Optional[str] = None


class RecommendationExplanation(BaseModel):
    why: List[str] = []
    trade_offs: List[str] = []
    confidence: float = 0.0
    evidence: List[str] = []


class ProductRecommendation(BaseModel):
    product: ProductSchema
    rank: int
    final_score: float
    preference_match: float
    spec_match: float
    value_score: float
    quality_score: float
    buy_recommendation: BuyRecommendation
    buy_confidence: float
    buy_reason: str
    explanation: RecommendationExplanation
    trend_indicator: TrendIndicator
    label: Optional[str] = None


class SearchResponse(BaseModel):
    query: str
    intent: IntentSchema
    products: List[ProductSchema]
    total: int
    demo_mode: bool = False
    request_id: str
    execution_time_ms: int


class RecommendResponse(BaseModel):
    query: str
    intent: IntentSchema
    recommendations: List[ProductRecommendation]
    demo_mode: bool = False
    request_id: str
    execution_time_ms: int


class ReviewAnalysisResponse(BaseModel):
    product_id: str
    trust_score: float
    sentiment_positive: float
    sentiment_negative: float
    sentiment_neutral: float
    common_pros: List[str]
    common_cons: List[str]
    most_praised_feature: Optional[str]
    most_criticized_feature: Optional[str]
    suspicious_review_count: int
    analysis_summary: str
    demo_mode: bool = False


class PriceIntelligenceResponse(BaseModel):
    product_id: str
    current_price: Optional[float]
    average_price: Optional[float]
    lowest_observed_price: Optional[float]
    highest_observed_price: Optional[float]
    price_trend: str
    discount_percentage: Optional[float]
    currency: str = "INR"
    buy_recommendation: str = "MONITOR"
    buy_confidence: float = 0.65
    buy_reason: str = ""
    history: List[Dict[str, Any]] = []
    demo_mode: bool = False


class SustainabilityResponse(BaseModel):
    product_id: str
    overall_score: float
    energy_efficiency_score: Optional[float]
    repairability_score: Optional[float]
    recyclability_score: Optional[float]
    materials_score: Optional[float]
    packaging_score: Optional[float]
    lifespan_score: Optional[float]
    evidence: List[str]
    demo_mode: bool = False


class TrendResponse(BaseModel):
    product_id: str
    indicator: TrendIndicator
    score: float
    signals: List[Dict[str, Any]]
    demo_mode: bool = False


class StorePriceListingSchema(BaseModel):
    store_name: str
    store_url: str
    matched_title: Optional[str] = None
    listed_price: float
    shipping_fee: float = 0.0
    instant_discount: float = 0.0
    effective_price: float
    currency: str = "INR"
    in_stock: bool = True
    seller_rating: float = 4.5
    delivery_estimate: str = "2-4 days"
    badge: Optional[str] = None
    is_live: bool = True
    price_diff_from_lowest: float = 0.0


class ExternalStoreLinkSchema(BaseModel):
    store_name: str
    url: str
    note: str = ""


class CrossStorePriceResponse(BaseModel):
    product_id: str
    product_name: str
    lowest_price: float
    highest_price: float
    max_savings: float
    best_store: str
    currency: str = "INR"
    stores: List[StorePriceListingSchema] = []
    external_links: List[ExternalStoreLinkSchema] = []
    demo_mode: bool = False


class ChatResponse(BaseModel):
    message: str
    conversation_id: str
    sources: List[str] = []
    products_mentioned: List[str] = []
    recommended_products: List[Dict[str, Any]] = []
    intent: Optional[Dict[str, Any]] = None
    suggested_followups: List[str] = []
    demo_mode: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
    fallback_used: bool = False
    demo_mode: bool = False
