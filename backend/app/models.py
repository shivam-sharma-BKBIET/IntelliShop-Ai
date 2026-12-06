from sqlalchemy import (
    Column, String, Float, Integer, Boolean, Text,
    JSON, DateTime, ForeignKey, Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from .database import Base


def gen_id():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=gen_id)
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    preferences = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    shopping_lists = relationship("ShoppingList", back_populates="user", cascade="all, delete-orphan")
    price_alerts = relationship("PriceAlert", back_populates="user", cascade="all, delete-orphan")


class Product(Base):
    __tablename__ = "products"
    id = Column(String, primary_key=True, default=gen_id)
    product_name = Column(String, nullable=False, index=True)
    brand = Column(String, index=True)
    category = Column(String, index=True)
    source = Column(String)
    source_url = Column(String)
    price = Column(Float)
    currency = Column(String, default="INR")
    original_price = Column(Float)
    discount = Column(Float)
    rating = Column(Float)
    review_count = Column(Integer)
    availability = Column(String)
    specifications = Column(JSON, default=dict)
    seller = Column(JSON, default=dict)
    shipping = Column(JSON, default=dict)
    return_policy = Column(JSON, default=dict)
    sustainability = Column(JSON, default=dict)
    review_trust_score = Column(Float)
    value_score = Column(Float)
    trend_score = Column(Float)
    data_confidence = Column(Float)
    last_updated = Column(DateTime(timezone=True), server_default=func.now())
    reviews = relationship("Review", back_populates="product", cascade="all, delete-orphan")
    price_history = relationship("PriceHistory", back_populates="product", cascade="all, delete-orphan")
    __table_args__ = (
        Index("ix_products_brand_category", "brand", "category"),
        Index("ix_products_cat_price", "category", "price"),
        Index("ix_products_last_updated", "last_updated"),
    )


class Review(Base):
    __tablename__ = "reviews"
    id = Column(String, primary_key=True, default=gen_id)
    product_id = Column(String, ForeignKey("products.id"), nullable=False, index=True)
    reviewer_name = Column(String)
    rating = Column(Float)
    title = Column(String)
    body = Column(Text)
    date = Column(String)
    verified_purchase = Column(Boolean, default=False)
    helpful_votes = Column(Integer, default=0)
    sentiment_score = Column(Float)
    trust_flag = Column(String)
    product = relationship("Product", back_populates="reviews")


class ReviewAnalysis(Base):
    __tablename__ = "review_analyses"
    id = Column(String, primary_key=True, default=gen_id)
    product_id = Column(String, ForeignKey("products.id"), nullable=False, unique=True, index=True)
    trust_score = Column(Float)
    sentiment_positive = Column(Float)
    sentiment_negative = Column(Float)
    sentiment_neutral = Column(Float)
    common_pros = Column(JSON, default=list)
    common_cons = Column(JSON, default=list)
    most_praised_feature = Column(String)
    most_criticized_feature = Column(String)
    suspicious_review_count = Column(Integer, default=0)
    analysis_summary = Column(Text)
    analyzed_at = Column(DateTime(timezone=True), server_default=func.now())


class PriceHistory(Base):
    __tablename__ = "price_history"
    id = Column(String, primary_key=True, default=gen_id)
    product_id = Column(String, ForeignKey("products.id"), nullable=False, index=True)
    price = Column(Float, nullable=False)
    currency = Column(String, default="INR")
    source = Column(String)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now())
    product = relationship("Product", back_populates="price_history")
    __table_args__ = (
        Index("ix_price_history_prod_rec", "product_id", "recorded_at"),
    )


class ShoppingList(Base):
    __tablename__ = "shopping_lists"
    id = Column(String, primary_key=True, default=gen_id)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    items = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    user = relationship("User", back_populates="shopping_lists")


class PriceAlert(Base):
    __tablename__ = "price_alerts"
    id = Column(String, primary_key=True, default=gen_id)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    product_id = Column(String, ForeignKey("products.id"), nullable=False, index=True)
    target_price = Column(Float, nullable=False)
    currency = Column(String, default="INR")
    is_active = Column(Boolean, default=True)
    triggered = Column(Boolean, default=False)
    triggered_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    user = relationship("User", back_populates="price_alerts")
    __table_args__ = (
        Index("ix_price_alerts_prod_active", "product_id", "is_active"),
    )


class TrendSignal(Base):
    __tablename__ = "trend_signals"
    id = Column(String, primary_key=True, default=gen_id)
    product_id = Column(String, ForeignKey("products.id"), nullable=False, index=True)
    signal_type = Column(String)
    signal_value = Column(Float)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now())


class SearchQuery(Base):
    __tablename__ = "search_queries"
    id = Column(String, primary_key=True, default=gen_id)
    query_text = Column(String)
    intent_data = Column(JSON, default=dict)
    results_count = Column(Integer, default=0)
    search_mode = Column(String, default="text")
    execution_time_ms = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SustainabilityScore(Base):
    __tablename__ = "sustainability_scores"
    id = Column(String, primary_key=True, default=gen_id)
    product_id = Column(String, ForeignKey("products.id"), nullable=False, unique=True, index=True)
    overall_score = Column(Float)
    energy_efficiency_score = Column(Float)
    repairability_score = Column(Float)
    recyclability_score = Column(Float)
    materials_score = Column(Float)
    packaging_score = Column(Float)
    lifespan_score = Column(Float)
    evidence = Column(JSON, default=list)
    calculated_at = Column(DateTime(timezone=True), server_default=func.now())


class Recommendation(Base):
    __tablename__ = "recommendations"
    id = Column(String, primary_key=True, default=gen_id)
    search_query_id = Column(String, ForeignKey("search_queries.id"), index=True)
    product_id = Column(String, ForeignKey("products.id"), index=True)
    rank = Column(Integer)
    final_score = Column(Float)
    preference_match = Column(Float)
    spec_match = Column(Float)
    value_score = Column(Float)
    quality_score = Column(Float)
    explanation = Column(JSON, default=dict)
    buy_recommendation = Column(String)
    buy_confidence = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class StoreListing(Base):
    __tablename__ = "store_listings"
    id = Column(String, primary_key=True, default=gen_id)
    product_id = Column(String, ForeignKey("products.id"), nullable=False, index=True)
    store_name = Column(String, nullable=False)
    store_url = Column(String, nullable=False)
    listed_price = Column(Float, nullable=False)
    shipping_fee = Column(Float, default=0.0)
    instant_discount = Column(Float, default=0.0)
    effective_price = Column(Float, nullable=False)
    currency = Column(String, default="INR")
    in_stock = Column(Boolean, default=True)
    seller_rating = Column(Float, default=4.5)
    delivery_estimate = Column(String, default="2-4 days")
    badge = Column(String, nullable=True)
    fetched_at = Column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        Index("ix_store_listings_prod_fetched", "product_id", "fetched_at"),
    )
