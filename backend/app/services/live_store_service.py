"""
Live multi-store product & price connector for Indian e-commerce platforms.
Queries real public store endpoints concurrently (no hardcoded demo catalog):
  - Croma (api.croma.com JSON API)
  - Reliance Digital (reliancedigital.in/ext/raven-api JSON API)
  - Tata CLiQ (searchbff.tatacliq.com JSON API)
  - Amazon.in (www.amazon.in search HTML when unthrottled)
  - Snapdeal (www.snapdeal.com search HTML)
Also provides direct clickable marketplace check-links for Flipkart, Meesho, Ajio.
"""
import re
import time
import unicodedata
import uuid
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeoutError
from typing import List, Dict, Any, Optional
from urllib.parse import quote_plus
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_LIVE_STORE_CACHE: Dict[str, tuple[float, List[Dict[str, Any]]]] = {}
_LIVE_CACHE_TTL_SEC = 180.0

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/html, */*",
    "Accept-Language": "en-IN,en;q=0.9",
}

_HTTP_CLIENT = httpx.Client(
    headers=_HEADERS,
    timeout=httpx.Timeout(5.5, connect=2.5),
    follow_redirects=True,
    limits=httpx.Limits(max_connections=30, max_keepalive_connections=15),
)

_STOP_WORDS = {
    "best", "good", "top", "cheap", "cheaper", "budget", "under", "below", "within", "above",
    "for", "with", "and", "or", "the", "a", "an", "in", "on", "of", "to", "me", "my",
    "find", "show", "give", "want", "need", "looking", "buy", "rs", "inr", "rupees",
    "ai", "ml", "ai/ml", "development", "work", "use", "sustainable", "eco", "friendly",
    "recommend", "suggest", "compare", "price", "prices", "review", "reviews", "please",
    "coding", "programming", "student", "students", "college", "office", "options",
    "should", "now", "wait", "sale", "better", "tell", "about", "check", "pros", "cons",
    "which", "one", "has", "have", "get", "what", "when", "where", "how", "vs", "versus",
}


def build_retail_query(raw_query: str, intent_dict: Optional[dict] = None) -> str:
    """Distill a natural-language shopping sentence into a crisp retail search string."""
    intent_dict = intent_dict or {}
    raw = (intent_dict.get("corrected_query") or raw_query or "").strip()
    # Strip currency + budget expressions like "under ₹70,000", "below 50k", "1.5 lakh"
    cleaned = re.sub(r"(?:under|below|within|above|over|upto)?\s*(?:₹|rs\.?|inr)\s*\d[\d,]*(?:\.\d+)?\s*(?:k|lakh|lac)?\b", " ", raw, flags=re.I)
    cleaned = re.sub(r"(?:under|below|within|upto)?\s*\b\d[\d,]*(?:\.\d+)?\s*(?:k|lakh|lac)\b", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"(?:under|below|within|upto)\s+\d[\d,]*", " ", cleaned, flags=re.I)
    tokens = [
        t.strip(".") for t in re.findall(r"[A-Za-z0-9\+\-\.]+", cleaned)
        if t.strip(".") and t.strip(".").lower() not in _STOP_WORDS
    ]

    # Ensure brands from intent are preserved; only append category if tokens are empty
    parts: List[str] = []
    for b in (intent_dict.get("brands") or []):
        if b.lower() not in [x.lower() for x in tokens]:
            parts.append(b)
    parts.extend(tokens)
    cat = intent_dict.get("category")
    if cat and not parts:
        parts.append(cat)

    query = " ".join(parts).strip()
    return query[:80] if query else (cat or raw[:60] or "laptop")


def _parse_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    cleaned = re.sub(r"(?:rs\.?|inr|₹)", "", str(val), flags=re.I)
    m = re.search(r"\d[\d,]*(?:\.\d+)?", cleaned)
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def _extract_specs_from_text(text: str) -> Dict[str, str]:
    specs: Dict[str, str] = {}
    if not text:
        return specs
    ram_m = re.search(r"\b((?:4|6|8|12|16|24|32|48|64)\s*GB)\s*(?:DDR\d\w*|LPDDR\d\w*|Unified|RAM)?\b", text, re.I)
    if ram_m:
        specs["ram"] = ram_m.group(1).replace(" ", "").upper()
    stor_m = re.search(r"(\d+\s*(?:GB|TB)\s*(?:NVMe\s*|PCIe\s*|M\.2\s*|UFS\s*|eMMC\s*)?(?:SSD|HDD|ROM|Storage))", text, re.I)
    if not stor_m:
        stor_m = re.search(r"\b(128\s*GB|256\s*GB|512\s*GB|[1-4]\s*TB)\b", text, re.I)
    if stor_m:
        specs["storage"] = stor_m.group(1).strip()
    cpu_m = re.search(
        r"((?:Intel\s+Core\s+(?:Ultra\s+\d(?:\s+\d{3}\w*)?|i\d(?:-\w+)?|(?:\d)\b)|AMD\s+Ryzen\s+(?:AI\s+\d(?:\s+\w*\d\w*)?|\d(?:\s+(?:Quad\s+Core\s+)?\d{4}\w*)?)|Apple\s+(?:M\d(?:\s+Pro|\s+Max|\s+Ultra)?|A\d+\s+Pro)|Snapdragon\s+(?:\d+\s+Gen\s+\d+|X(?:\s+[A-Z0-9-]+)?)))",
        text,
        re.I,
    )
    if cpu_m:
        specs["processor"] = cpu_m.group(1).strip()
    disp_m = re.search(r"(\d{1,2}(?:\.\d)?\s*(?:inch|\")(?:\s+(?:OLED|AMOLED|IPS|QLED|FHD|Full\s+HD|4K|WUXGA|Retina))?)", text, re.I)
    if not disp_m:
        disp_m = re.search(r"(\d{1,2}(?:\.\d)?\s*cm)", text, re.I)
    if disp_m:
        specs["display"] = disp_m.group(1).strip()
    return specs


def _clean_text(text: Optional[str]) -> str:
    """Normalize fancy Unicode variants (e.g. mathematical bold) and collapse whitespace."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFKC", str(text))
    return re.sub(r"\s+", " ", norm).strip()


_ACCESSORY_RE = re.compile(
    r"\b(?:backpack|laptop bags?|tote|satchel|handbag|briefcase|sleeve|covers?|cases?|"
    r"back cover|flip cover|bumper case|magsafe case|mag-safe case|screen protector|screen guard|"
    r"tempered glass|lens protector|charger|adapter|cooling pad|laptop stand|phone stand|watch strap|"
    r"watch band|cable|pendrive|flash drive|memory card|sd card|microsd|external ssd|hard drive|hdd|"
    r"router|tripod|gimbal|ring light|apple pencil|stylus|surge protector|smart plug|"
    r"vinyl|sticker|skin|screwdriver|tool kit|cleaning kit|"
    r"converter|powerbank|power bank|desk|study table|usb hub|webcam|mouse|keyboard|selfie|"
    r"speaker|soundbar|shoe rack|shoe stand|shoe polish|shoe bag|shoe dryer|shoe dehumidifier)\b"
)
_HEADPHONE_RE = re.compile(
    r"\b(?:headphone|headphones|earbud|earbuds|earphone|earphones|airpod|airpods|wh-1000\w*|"
    r"wh-ch\d+\w*|wf-1000\w*|wf-\w+|airdopes|neckband|headset|true wireless|tws|quietcomfort|rockerz)\b"
)
_WATCH_RE = re.compile(r"\b(?:smartwatch|smartwatches|smart watch|fitness band|wrist watch|analog watch|digital watch|watch)\b")
_TABLET_RE = re.compile(r"\b(?:ipad|tablet|tablets)\b")
_TV_RE = re.compile(r"\b(?:qled|oled tv|smart tv|television|4k tv|led tv)\b")
_LAPTOP_RE = re.compile(
    r"\b(?:laptop|laptops|notebook|macbook|thinkpad|ideapad|vivobook|zenbook|expertbook|inspiron|"
    r"pavilion|victus|omnibook|elitebook|probook|envy|spectre|latitude|vostro|alienware|"
    r"yoga|legion|loq|nitro|predator|swift|katana|cyborg|lg gram|galaxy book|surface pro|chromebook)\b"
)
_PHONE_RE = re.compile(
    r"\b(?:iphone|smartphone|smartphones|mobile phone|galaxy [szmaf]\w*|oneplus|redmi|realme|"
    r"iqoo|poco|vivo|oppo|motorola|moto g\w*|moto edge\w*|razr|pixel|nothing phone|cmf phone|"
    r"xperia|honor|tecno|infinix|lava|nokia|redmagic|rog phone|5g mobile|5g phone)\b"
)
_APPLIANCE_RE = re.compile(
    r"\b(?:washing machine|water purifier|induction|refrigerator|microwave|air conditioner|split ac|window ac|inverter ac|\d(?:\.\d)?\s*ton\s*ac|vacuum|air fryer)\b"
)
_CLOTHING_RE = re.compile(
    r"\b(?:jeans|denim|shirt|t-?shirt|tee|trouser|trousers|pants|pant|chino|chinos|jogger|joggers|"
    r"trackpant|jacket|hoodie|sweatshirt|sweater|cardigan|kurta|kurti|saree|dress|skirt|shorts|"
    r"blazer|coat|legging|leggings|pullover|overshirt|polo|cargo|apparel|clothing)\b"
)
_FOOTWEAR_RE = re.compile(
    r"\b(?:shoe|shoes|sneaker|sneakers|running shoes?|footwear|sandal|sandals|loafer|loafers|"
    r"boot|boots|slipper|slippers|flip flops?|trainer|trainers)\b"
)


def _guess_category(name: str, fallback_cat: Optional[str] = None) -> str:
    nl = _clean_text(name).lower()
    # Strip compatibility clauses & earbud "charging case" phrases without cutting clothing fit terms ("Baggy Fit", "Slim Fit")
    primary_nl = re.sub(
        r"\b(?:with\s+(?:wireless\s+)?charging\s+case|(?:compatible\s+with|works\s+with|designed\s+for|made\s+for|suitable\s+for|supports?)\s+[^,|();.]+)",
        " ",
        nl,
    )

    # Audio & wearables first so "Wireless Earbuds ... Charging Case" never falls into accessories
    if _HEADPHONE_RE.search(primary_nl):
        return "headphones"
    if _ACCESSORY_RE.search(primary_nl):
        return "accessories"
    if _WATCH_RE.search(primary_nl):
        return "smartwatch"
    if _TABLET_RE.search(primary_nl):
        return "tablet"
    if _TV_RE.search(primary_nl):
        return "television"
    if _LAPTOP_RE.search(primary_nl):
        return "laptop"
    if _PHONE_RE.search(primary_nl) or ("5g" in primary_nl and ("ram" in primary_nl or "rom" in primary_nl)):
        return "smartphone"
    if _APPLIANCE_RE.search(primary_nl):
        return "home_appliance"
    if _CLOTHING_RE.search(primary_nl):
        return "clothing"
    if _FOOTWEAR_RE.search(primary_nl):
        return "footwear"
    if re.search(r"\b(?:dslr|mirrorless|camcorder|action cam|gopro|digital camera)\b", primary_nl):
        return "camera"
    if re.search(r"\b(?:gaming chair|office chair|ergonomic chair|study table|office desk|bookshelf|sofa|recliner|furniture)\b", primary_nl):
        return "furniture"
    if re.search(r"\b(?:playstation|ps5|xbox|nintendo|gaming console|gamepad|joystick)\b", primary_nl):
        return "gaming"
    if re.search(r"\b(?:perfume|fragrance|eau de|serum|moisturizer|moisturiser|moisturizing|moisturising|sunscreen|shampoo|conditioner|lipstick|lip gloss|lip balm|foundation|concealer|eyeliner|kajal|mascara|blush|primer|compact|highlighter|nail polish|makeup|cosmetic|cosmetics|face wash|body wash|cleanser|skincare|lotion|face cream|day cream|night cream|toner|scrub)\b", primary_nl):
        return "beauty"
    if re.search(r"\b(?:paperback|hardcover|hardback|kindle edition|novel|textbook|books?)\b", primary_nl):
        return "books"
    return fallback_cat or "electronics"


_NOISE_BRAND_TOKENS = {
    "by", "new", "original", "portable", "wireless", "smart", "semi", "automatic",
    "men", "men's", "mens", "women", "women's", "womens", "women’s", "unisex", "pack", "set",
    "combo", "all", "latest", "mini", "best", "top", "pro", "professional",
}

_KNOWN_BRAND_CUES = [
    ("apple", "Apple"), ("iphone", "Apple"), ("macbook", "Apple"), ("ipad", "Apple"), ("airpods", "Apple"),
    ("samsung", "Samsung"), ("galaxy", "Samsung"),
    ("oneplus", "OnePlus"), ("sony", "Sony"), ("lg", "LG"), ("lenovo", "Lenovo"),
    ("thinkpad", "Lenovo"), ("ideapad", "Lenovo"), ("dell", "Dell"), ("inspiron", "Dell"),
    ("hp", "HP"), ("pavilion", "HP"), ("victus", "HP"), ("asus", "ASUS"), ("vivobook", "ASUS"),
    ("zenbook", "ASUS"), ("acer", "Acer"), ("msi", "MSI"), ("xiaomi", "Xiaomi"),
    ("redmi", "Xiaomi"), ("poco", "Xiaomi"), ("realme", "Realme"), ("vivo", "Vivo"),
    ("oppo", "Oppo"), ("iqoo", "iQOO"), ("motorola", "Motorola"), ("nothing", "Nothing"),
    ("google", "Google"), ("pixel", "Google"), ("nike", "Nike"), ("adidas", "Adidas"),
    ("puma", "Puma"), ("reebok", "Reebok"), ("skechers", "Skechers"), ("levi's", "Levi's"),
    ("levis", "Levi's"), ("zara", "Zara"), ("jbl", "JBL"), ("boat", "boAt"), ("bose", "Bose"),
    ("sennheiser", "Sennheiser"), ("dyson", "Dyson"), ("philips", "Philips"), ("canon", "Canon"),
    ("nikon", "Nikon"), ("logitech", "Logitech"), ("keychron", "Keychron"), ("whirlpool", "Whirlpool"),
    ("lakme", "Lakme"), ("lakmé", "Lakme"), ("maybelline", "Maybelline"), ("cetaphil", "Cetaphil"),
    ("minimalist", "Minimalist"), ("nivea", "Nivea"), ("garnier", "Garnier"), ("mamaearth", "Mamaearth"),
    ("vaseline", "Vaseline"), ("foxtale", "Foxtale"), ("wishcare", "WishCare"), ("campus", "Campus"),
]


def _infer_brand(name: str, raw_brand: Optional[str] = None) -> str:
    """Resolve clean brand name, avoiding garbage prefixes like '2026', 'By', or 'Portable'."""
    rb = _clean_text(raw_brand)
    nl = _clean_text(name).lower()
    if rb and rb.lower() not in _NOISE_BRAND_TOKENS and not rb.isdigit() and len(rb) >= 2:
        return rb
    for kw, canonical in _KNOWN_BRAND_CUES:
        if re.search(rf"\b{re.escape(kw)}\b", nl):
            return canonical
    first = _clean_text(name).split()[0] if _clean_text(name) else ""
    if first and first.lower() not in _NOISE_BRAND_TOKENS and not first.isdigit() and len(first) >= 2:
        return first
    return "Generic"


def _make_stable_id(store: str, external_key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"intellishop:{store}:{external_key}"))


# ── Individual Live Store Fetchers ────────────────────────────────────────────

def fetch_croma(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    url = (
        f"https://api.croma.com/searchservices/v1/search"
        f"?currentPage=0&query={quote_plus(query)}%3Arelevance&fields=FULL&channel=WEB&channelCode=400049"
    )
    items: List[Dict[str, Any]] = []
    try:
        r = _HTTP_CLIENT.get(url)
        if r.status_code != 200:
            return items
        data = r.json()
        for p in (data.get("products") or [])[:limit]:
            price_val = _parse_float((p.get("price") or {}).get("value"))
            if not price_val or price_val <= 0:
                continue
            mrp_val = _parse_float((p.get("mrp") or {}).get("value")) or price_val
            discount = round((mrp_val - price_val) / mrp_val * 100, 2) if mrp_val > price_val else 0.0
            rel_url = p.get("url") or ""
            full_url = f"https://www.croma.com{rel_url}" if rel_url.startswith("/") else rel_url
            name = p.get("name") or "Product"
            desc = re.sub(r"<[^>]+>", " ", str(p.get("quickViewDesc") or p.get("summary") or ""))
            rating = _parse_float(p.get("averageRating") or p.get("finalReviewRating")) or 4.2
            rev_count = int(p.get("numberOfReviews") or p.get("finalReviewRatingCount") or 0)
            code = str(p.get("code") or full_url)
            img = p.get("plpImage")
            if img and img.startswith("//"):
                img = f"https:{img}"
            items.append({
                "id": _make_stable_id("croma", code),
                "product_name": name,
                "brand": _infer_brand(name, p.get("manufacturer")),
                "category": _guess_category(name),
                "source": "Croma",
                "source_url": full_url if full_url.startswith(("http://", "https://")) else "https://www.croma.com",
                "price": price_val,
                "currency": "INR",
                "original_price": mrp_val,
                "discount": discount,
                "rating": round(min(5.0, max(1.0, rating)), 1),
                "review_count": rev_count,
                "availability": "In Stock" if p.get("stockFlag", True) else "Out of Stock",
                "specifications": _extract_specs_from_text(f"{name} {desc}"),
                "seller": {"name": "Croma (Tata Digital)", "rating": 4.5},
                "shipping": {"free": True, "estimated_days": "2-4"},
                "return_policy": {"days": 7, "type": "replacement"},
                "sustainability": {"energy_star": "energy" in desc.lower() or "oled" in name.lower()},
                "image_url": img,
            })
    except Exception as exc:
        logger.warning("Croma live fetch failed: %s", exc)
    return items


def fetch_reliance_digital(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    url = f"https://www.reliancedigital.in/ext/raven-api/catalog/v1.0/products?q={quote_plus(query)}&page_size={limit}"
    items: List[Dict[str, Any]] = []
    try:
        r = _HTTP_CLIENT.get(url)
        if r.status_code != 200:
            return items
        data = r.json()
        for p in (data.get("items") or [])[:limit]:
            price_obj = p.get("price") or {}
            eff = _parse_float((price_obj.get("effective") or {}).get("min"))
            if not eff or eff <= 0:
                continue
            mrp = _parse_float((price_obj.get("marked") or {}).get("min")) or eff
            discount = round((mrp - eff) / mrp * 100, 2) if mrp > eff else 0.0
            slug = p.get("slug") or ""
            full_url = f"https://www.reliancedigital.in/product/{slug}" if slug else "https://www.reliancedigital.in"
            name = p.get("name") or "Product"
            brand = _infer_brand(name, (p.get("brand") or {}).get("name"))
            rating = _parse_float(p.get("rating")) or 4.3
            medias = p.get("medias") or []
            img = medias[0].get("url") if medias and isinstance(medias[0], dict) else None
            code = str(p.get("item_code") or p.get("uid") or slug)
            items.append({
                "id": _make_stable_id("reliancedigital", code),
                "product_name": name,
                "brand": brand,
                "category": _guess_category(name),
                "source": "Reliance Digital",
                "source_url": full_url,
                "price": eff,
                "currency": "INR",
                "original_price": mrp,
                "discount": discount,
                "rating": round(min(5.0, max(1.0, rating)), 1),
                "review_count": 0,
                "availability": "In Stock" if p.get("sellable", True) else "Out of Stock",
                "specifications": _extract_specs_from_text(f"{name} {p.get('description', '')}"),
                "seller": {"name": "Reliance Digital", "rating": 4.4},
                "shipping": {"free": True, "estimated_days": "2-5"},
                "return_policy": {"days": 7, "type": "replacement"},
                "sustainability": {},
                "image_url": img,
            })
    except Exception as exc:
        logger.warning("Reliance Digital live fetch failed: %s", exc)
    return items


def fetch_tatacliq(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    url = (
        f"https://searchbff.tatacliq.com/products/mpl/search"
        f"?searchText={quote_plus(query)}%3Arelevance%3AinStockFlag%3Atrue"
        f"&isKeywordRedirect=false&isKeywordRedirectEnabled=false"
        f"&channel=WEB&pageSize={limit}&typeID=all&page=0&isTextSearch=true"
    )
    items: List[Dict[str, Any]] = []
    try:
        r = _HTTP_CLIENT.get(url)
        if r.status_code != 200:
            return items
        data = r.json()
        for p in (data.get("searchresult") or [])[:limit]:
            p_info = p.get("price") or {}
            sell = _parse_float((p_info.get("sellingPrice") or {}).get("doubleValue"))
            if not sell or sell <= 0:
                continue
            mrp = _parse_float((p_info.get("mrpPrice") or {}).get("doubleValue")) or sell
            discount = round((mrp - sell) / mrp * 100, 2) if mrp > sell else 0.0
            web_url = p.get("webURL") or ""
            full_url = f"https://www.tatacliq.com{web_url}" if web_url.startswith("/") else web_url
            if not full_url.startswith(("http://", "https://")):
                full_url = "https://www.tatacliq.com"
            name = p.get("productname") or "Product"
            brand = _infer_brand(name, p.get("brandname"))
            rating = _parse_float(p.get("averageRating")) or 4.2
            rev_count = int(p.get("ratingCount") or 0)
            img = p.get("imageURL")
            if img and img.startswith("//"):
                img = f"https:{img}"
            code = str(p.get("productId") or web_url or name)
            items.append({
                "id": _make_stable_id("tatacliq", code),
                "product_name": name,
                "brand": brand,
                "category": _guess_category(name),
                "source": "Tata CLiQ",
                "source_url": full_url,
                "price": sell,
                "currency": "INR",
                "original_price": mrp,
                "discount": discount,
                "rating": round(min(5.0, max(1.0, rating)), 1),
                "review_count": rev_count,
                "availability": "In Stock",
                "specifications": _extract_specs_from_text(name),
                "seller": {"name": "Tata CLiQ", "rating": 4.4},
                "shipping": {"free": True, "estimated_days": "3-5"},
                "return_policy": {"days": 7, "type": "replacement"},
                "sustainability": {},
                "image_url": img,
            })
    except Exception as exc:
        logger.warning("Tata CLiQ live fetch failed: %s", exc)
    return items


def fetch_amazon(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    url = f"https://www.amazon.in/s?k={quote_plus(query)}"
    items: List[Dict[str, Any]] = []
    try:
        r = _HTTP_CLIENT.get(url)
        if r.status_code != 200 or "captcha" in r.text.lower() or "robot check" in r.text.lower():
            return items
        soup = BeautifulSoup(r.text, "html.parser")
        for c in soup.select('div[data-component-type="s-search-result"]')[:limit]:
            asin = c.get("data-asin", "").strip()
            if not asin:
                continue
            price_el = c.select_one("span.a-price-whole")
            price_val = _parse_float(price_el.get_text(strip=True) if price_el else None)
            if not price_val or price_val <= 0:
                continue
            mrp_el = c.select_one("span.a-price.a-text-price span.a-offscreen")
            mrp_val = _parse_float(mrp_el.get_text(strip=True) if mrp_el else None) or price_val
            discount = round((mrp_val - price_val) / mrp_val * 100, 2) if mrp_val > price_val else 0.0
            title_el = (
                c.select_one("a h2 span")
                or c.select_one("a h2")
                or c.select_one("h2 a span")
                or c.select_one("h2 span")
                or c.select_one("h2")
            )
            raw_title = title_el.get_text(" ", strip=True) if title_el else ""
            # Amazon fashion cards often render brand in a separate leading <h2> without an <a>
            h2_texts = [h.get_text(" ", strip=True) for h in c.select("h2") if h.get_text(strip=True)]
            brand_name = ""
            if len(h2_texts) >= 2 and h2_texts[0] != raw_title and len(h2_texts[0]) <= 40:
                brand_name = h2_texts[0]
            name = f"{brand_name} {raw_title}".strip() if (brand_name and brand_name.lower() not in raw_title.lower()) else raw_title
            if not name or len(name) < 4:
                continue
            rating_el = c.select_one("span.a-icon-alt")
            rating = _parse_float((rating_el.get_text(strip=True).split()[0]) if rating_el else None) or 4.3
            rev_el = c.select_one("span.a-size-base.s-underline-text")
            rev_count = int(_parse_float(rev_el.get_text(strip=True) if rev_el else None) or 0)
            img_el = c.select_one("img.s-image")
            items.append({
                "id": _make_stable_id("amazon", asin),
                "product_name": name,
                "brand": _infer_brand(name, brand_name),
                "category": _guess_category(name),
                "source": "Amazon.in",
                "source_url": f"https://www.amazon.in/dp/{asin}",
                "price": price_val,
                "currency": "INR",
                "original_price": mrp_val,
                "discount": discount,
                "rating": round(min(5.0, max(1.0, rating)), 1),
                "review_count": rev_count,
                "availability": "In Stock",
                "specifications": _extract_specs_from_text(name),
                "seller": {"name": "Amazon.in", "rating": 4.6},
                "shipping": {"free": True, "estimated_days": "1-3"},
                "return_policy": {"days": 7, "type": "replacement"},
                "sustainability": {},
                "image_url": img_el.get("src") if img_el else None,
            })
    except Exception as exc:
        logger.warning("Amazon.in live fetch failed: %s", exc)
    return items


def fetch_snapdeal(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    url = f"https://www.snapdeal.com/search?keyword={quote_plus(query)}"
    items: List[Dict[str, Any]] = []
    try:
        r = _HTTP_CLIENT.get(url)
        if r.status_code != 200:
            return items
        soup = BeautifulSoup(r.text, "html.parser")
        for c in soup.select("div.product-tuple-listing")[:limit]:
            t_el = c.select_one("p.product-title")
            p_el = c.select_one("span.product-price")
            a_el = c.select_one("a.dp-widget-link")
            if not (t_el and p_el and a_el):
                continue
            price_val = _parse_float(p_el.get_text(strip=True))
            if not price_val or price_val <= 0:
                continue
            name = t_el.get_text(strip=True)
            href = a_el.get("href", "")
            if href.startswith("/"):
                href = f"https://www.snapdeal.com{href}"
            elif not href.startswith(("http://", "https://")):
                href = "https://www.snapdeal.com"
            mrp_el = c.select_one("span.product-desc-price")
            mrp_val = _parse_float(mrp_el.get_text(strip=True) if mrp_el else None) or price_val
            discount = round((mrp_val - price_val) / mrp_val * 100, 2) if mrp_val > price_val else 0.0
            items.append({
                "id": _make_stable_id("snapdeal", href or name),
                "product_name": name,
                "brand": _infer_brand(name),
                "category": _guess_category(name),
                "source": "Snapdeal",
                "source_url": href,
                "price": price_val,
                "currency": "INR",
                "original_price": mrp_val,
                "discount": discount,
                "rating": 4.0,
                "review_count": 0,
                "availability": "In Stock",
                "specifications": _extract_specs_from_text(name),
                "seller": {"name": "Snapdeal", "rating": 4.1},
                "shipping": {"free": True, "estimated_days": "3-6"},
                "return_policy": {"days": 7, "type": "replacement"},
                "sustainability": {},
                "image_url": None,
            })
    except Exception as exc:
        logger.warning("Snapdeal live fetch failed: %s", exc)
    return items


_NON_ELECTRONICS_CATEGORIES = {"clothing", "footwear", "beauty", "books", "furniture"}


def search_all_live_stores(
    query: str, limit_per_store: int = 6, category: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Query relevant live Indian shopping sources concurrently with a short-lived cache."""
    cat_key = (category or "all").strip().lower()
    cache_key = f"{(query or '').strip().lower()}::{cat_key}::{limit_per_store}"
    now = time.monotonic()
    cached = _LIVE_STORE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _LIVE_CACHE_TTL_SEC:
        return [dict(item) for item in cached[1]]

    if cat_key in _NON_ELECTRONICS_CATEGORIES:
        # Croma & Reliance Digital only carry electronics/appliances; skip them for fashion/lifestyle queries
        fetchers = [
            ("Tata CLiQ", fetch_tatacliq),
            ("Amazon.in", fetch_amazon),
            ("Snapdeal", fetch_snapdeal),
        ]
    else:
        fetchers = [
            ("Croma", fetch_croma),
            ("Reliance Digital", fetch_reliance_digital),
            ("Tata CLiQ", fetch_tatacliq),
            ("Amazon.in", fetch_amazon),
            ("Snapdeal", fetch_snapdeal),
        ]
    all_items: List[Dict[str, Any]] = []
    sources_hit: set[str] = set()
    start_t = time.monotonic()
    pool = ThreadPoolExecutor(max_workers=len(fetchers))
    try:
        future_map = {pool.submit(fn, query, limit_per_store): name for name, fn in fetchers}
        try:
            for fut in as_completed(future_map, timeout=5.8):
                try:
                    res = fut.result(timeout=0.5)
                    if res:
                        all_items.extend(res)
                        sources_hit.add(future_map[fut])
                except Exception as exc:
                    logger.warning("Live store worker %s error: %s", future_map[fut], exc)
                elapsed = time.monotonic() - start_t
                # Fast-path early exit once strong live coverage is already collected
                if (len(all_items) >= 8 and len(sources_hit) >= 2) or (len(all_items) >= 6 and elapsed >= 1.8):
                    break
        except FuturesTimeoutError:
            logger.info("Live store search hit 5.8s budget for '%s' (%d items collected)", query, len(all_items))
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    if all_items:
        if len(_LIVE_STORE_CACHE) >= 60:
            oldest_key = min(_LIVE_STORE_CACHE, key=lambda k: _LIVE_STORE_CACHE[k][0])
            _LIVE_STORE_CACHE.pop(oldest_key, None)
        _LIVE_STORE_CACHE[cache_key] = (now, all_items)
    return [dict(item) for item in all_items]


def _match_score(target_name: str, candidate_name: str, target_price: float, cand_price: float) -> float:
    """Compute strict product-equivalence similarity between selected product and another store's listing."""
    t_cat = _guess_category(target_name)
    c_cat = _guess_category(candidate_name)
    if c_cat == "accessories" and t_cat != "accessories":
        return 0.0
    if t_cat not in ("electronics", "") and c_cat not in ("electronics", "") and t_cat != c_cat:
        return 0.0

    t_brand = _infer_brand(target_name).lower()
    c_brand = _infer_brand(candidate_name).lower()
    if t_brand != "generic" and c_brand != "generic" and t_brand != c_brand:
        return 0.0

    # Reject different model numbers, codes, or variant tiers (e.g. WH-1000XM5 vs WH-1000XM6 / WF1000XM5, iPhone 17 Pro vs Pro Max / iPhone 16)
    t_words = set(re.findall(r"[a-z0-9]+", target_name.lower()))
    c_words = set(re.findall(r"[a-z0-9]+", candidate_name.lower()))
    t_compact = re.sub(r"[^a-z0-9]", "", target_name.lower())
    c_compact = re.sub(r"[^a-z0-9]", "", candidate_name.lower())

    for tier in ("max", "ultra", "plus", "mini", "pro"):
        if (tier in t_words) != (tier in c_words):
            return 0.0

    # Check alphanumeric model codes (e.g. xm5 vs xm6, s24 vs s26, wf vs wh)
    t_codes = {w for w in t_words if any(ch.isdigit() for ch in w) and not re.fullmatch(r"\d+(?:gb|tb|mp|mah|hz|w|cm|mm|kg|l|star)|[45]g|[48]k|3d", w)}
    c_codes = {w for w in c_words if any(ch.isdigit() for ch in w) and not re.fullmatch(r"\d+(?:gb|tb|mp|mah|hz|w|cm|mm|kg|l|star)|[45]g|[48]k|3d", w)}
    t_nums = {w for w in t_codes if w.isdigit() and 1 <= len(w) <= 3}
    c_nums = {w for w in c_codes if w.isdigit() and 1 <= len(w) <= 3}
    if t_nums and c_nums and not (t_nums & c_nums):
        return 0.0
    t_alnum = {w for w in t_codes if not w.isdigit()}
    c_alnum = {w for w in c_codes if not w.isdigit()}
    if t_alnum and c_alnum and not (t_alnum & c_alnum):
        # Allow hyphenless match like wh1000xm5 vs wh + 1000xm5
        if not any(code in c_compact for code in t_alnum):
            return 0.0
    # Guard Sony WH vs WF (over-ear vs earbuds)
    if ("wh" in t_words or "wh1000" in t_compact) and ("wf" in c_words or "wf1000" in c_compact):
        return 0.0

    stop = {"with", "and", "for", "the", "inch", "home", "grey", "black", "silver", "blue", "edition", "windows", "office", "gb", "ram", "ssd"}
    t_tokens = t_words - stop
    c_tokens = c_words - stop
    if not t_tokens or not c_tokens:
        return 0.0
    overlap = len(t_tokens & c_tokens) / max(min(len(t_tokens), len(c_tokens)), 1)
    # Reject wild price outliers (e.g. phone case ₹499 vs phone ₹65,000)
    if target_price > 0 and cand_price > 0:
        ratio = cand_price / target_price
        if ratio < 0.55 or ratio > 1.65:
            return 0.0
    return overlap


def build_external_store_links(product_name: str) -> List[Dict[str, str]]:
    """Build clickable live search links across major Indian shopping sites for any product."""
    words = [
        w for w in re.findall(r"[A-Za-z0-9\-\+]+", product_name or "")
        if w.lower() not in {"(", ")", "with", "and", "inch"}
    ]
    q_enc = quote_plus(" ".join(words[:6]) if words else (product_name or "product"))
    return [
        {"store_name": "Flipkart", "url": f"https://www.flipkart.com/search?q={q_enc}", "note": "Live product search on Flipkart"},
        {"store_name": "Amazon.in", "url": f"https://www.amazon.in/s?k={q_enc}", "note": "Live product search on Amazon.in"},
        {"store_name": "Meesho", "url": f"https://www.meesho.com/search?q={q_enc}", "note": "Live product search on Meesho"},
        {"store_name": "Ajio", "url": f"https://www.ajio.com/search/?text={q_enc}", "note": "Live product search on Ajio"},
        {"store_name": "Croma", "url": f"https://www.croma.com/searchB?q={q_enc}%3Arelevance", "note": "Live product search on Croma"},
        {"store_name": "Reliance Digital", "url": f"https://www.reliancedigital.in/products?q={q_enc}", "note": "Live product search on Reliance Digital"},
    ]


def fetch_live_reviews(source_url: str, max_reviews: int = 8) -> List[Dict[str, Any]]:
    """Fetch public verified customer review snippets when an Amazon/store product page exposes them."""
    if not source_url or "amazon.in" not in source_url.lower():
        return []
    reviews: List[Dict[str, Any]] = []
    try:
        resp = _HTTP_CLIENT.get(source_url)
        if resp.status_code != 200 or "captcha" in resp.text.lower():
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        for card in soup.select("div[data-hook='review']")[:max_reviews]:
            author_el = card.select_one(".a-profile-name")
            rating_el = card.select_one("i[data-hook='review-star-rating'] span, i.a-icon-star span")
            title_el = card.select_one("a[data-hook='review-title'] span:last-child, span[data-hook='review-title']")
            body_el = card.select_one("span[data-hook='review-body'] span")
            date_el = card.select_one("span[data-hook='review-date']")
            verified_el = card.select_one("span[data-hook='avp-badge']")
            body = _clean_text(body_el.get_text(" ", strip=True) if body_el else "")
            if not body or len(body) < 12:
                continue
            rating_val = _parse_float(rating_el.get_text(" ", strip=True) if rating_el else "4.0") or 4.0
            reviews.append({
                "id": str(uuid.uuid4()),
                "reviewer_name": _clean_text(author_el.get_text(" ", strip=True) if author_el else "Amazon Buyer")[:80],
                "rating": min(5.0, max(1.0, float(rating_val))),
                "title": _clean_text(title_el.get_text(" ", strip=True) if title_el else "Customer Review")[:180],
                "body": body[:800],
                "date": _clean_text(date_el.get_text(" ", strip=True) if date_el else "")[:60],
                "verified_purchase": bool(verified_el),
                "helpful_votes": 1,
            })
    except Exception as exc:
        logger.debug("Live review fetch skipped for %s: %s", source_url, exc)
    return reviews


def fetch_live_cross_store_offers(product: Dict[str, Any]) -> Dict[str, Any]:
    """
    For a final selected product, query live stores concurrently to find real prices
    and exact clickable product URLs for that product across Indian shopping sites.
    """
    product_name = product.get("product_name", "")
    brand = (product.get("brand") or "").strip()
    base_price = float(product.get("price") or 0.0)

    # Compact query: brand + first 5 meaningful tokens (e.g. "Lenovo IdeaPad Slim 3 i5")
    words = [w for w in re.findall(r"[A-Za-z0-9\-\+]+", product_name) if w.lower() not in {"(", ")", "with", "and", "inch"}]
    short_q = " ".join(words[:5]) if words else product_name

    live_candidates = search_all_live_stores(short_q, limit_per_store=5)

    # Keep the best-matching listing per store
    best_by_store: Dict[str, Dict[str, Any]] = {}
    # Always include the product's own live source listing
    own_source = product.get("source") or "Direct Store"
    if product.get("source_url") and base_price > 0:
        best_by_store[own_source] = {
            "store_name": own_source,
            "store_url": product["source_url"],
            "matched_title": product_name,
            "listed_price": base_price,
            "shipping_fee": 0.0,
            "instant_discount": 0.0,
            "effective_price": base_price,
            "currency": "INR",
            "in_stock": product.get("availability", "In Stock") == "In Stock",
            "seller_rating": float((product.get("seller") or {}).get("rating") or 4.5),
            "delivery_estimate": str((product.get("shipping") or {}).get("estimated_days") or "2-4") + " days",
            "badge": None,
            "is_live": True,
        }

    for cand in live_candidates:
        store = cand.get("source") or "Store"
        sim = _match_score(product_name, cand.get("product_name", ""), base_price, cand.get("price") or 0)
        # Require strong product-name token overlap
        if sim < 0.45:
            continue
        existing = best_by_store.get(store)
        if existing and existing.get("_sim", 1.0) >= sim:
            continue
        price_val = float(cand["price"])
        best_by_store[store] = {
            "store_name": store,
            "store_url": cand["source_url"],
            "matched_title": cand["product_name"],
            "listed_price": price_val,
            "shipping_fee": 0.0,
            "instant_discount": 0.0,
            "effective_price": price_val,
            "currency": "INR",
            "in_stock": cand.get("availability", "In Stock") == "In Stock",
            "seller_rating": float((cand.get("seller") or {}).get("rating") or 4.3),
            "delivery_estimate": str((cand.get("shipping") or {}).get("estimated_days") or "2-5") + " days",
            "badge": None,
            "is_live": True,
            "_sim": sim,
        }

    # Build final sorted live store offers
    stores = []
    for item in best_by_store.values():
        item.pop("_sim", None)
        stores.append(item)

    stores.sort(key=lambda s: (not s["in_stock"], s["effective_price"]))
    lowest = stores[0]["effective_price"] if stores else base_price
    highest = max((s["effective_price"] for s in stores), default=lowest)
    for idx, s in enumerate(stores):
        s["price_diff_from_lowest"] = round(s["effective_price"] - lowest, 2)
        if idx == 0 and s["in_stock"]:
            s["badge"] = "BEST_DEAL"

    external_check_links = build_external_store_links(product_name)

    return {
        "product_id": product["id"],
        "product_name": product_name,
        "lowest_price": round(lowest, 2),
        "highest_price": round(highest, 2),
        "max_savings": round(max(0.0, highest - lowest), 2),
        "best_store": stores[0]["store_name"] if stores else own_source,
        "currency": "INR",
        "stores": stores,
        "external_links": external_check_links,
        "demo_mode": False,
    }
