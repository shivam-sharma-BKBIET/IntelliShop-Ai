"""
IBM watsonx.ai service wrapper with demo-mode fallback.
REQUIRES VERIFICATION: IBM watsonx.ai Lite plan availability and token limits
depend on your IBM Cloud account. Falls back to demo mode if credentials are
not configured.
"""
import os
import re
import io
import json
import base64
import logging
from difflib import get_close_matches
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Optional
import httpx
from ..config import settings, is_service_allowed

logger = logging.getLogger(__name__)

_COMPOUND_PATTERNS = [
    (re.compile(r"\bi[\s\-]*phone(\d+)\b", re.I), r"iphone \1"),
    (re.compile(r"\bi[\s\-]+phone(s)?\b", re.I), r"iphone\1"),
    (re.compile(r"\b(galaxy|oneplus|pixel|redmi|realme|poco|iqoo|macbook|ipad|airpods)(\d+)\b", re.I), r"\1 \2"),
    (re.compile(r"\bone[\s\-]+plus\b", re.I), "oneplus"),
    (re.compile(r"\bmac[\s\-]+book\b", re.I), "macbook"),
    (re.compile(r"\bair[\s\-]+pod(s)?\b", re.I), "airpods"),
    (re.compile(r"\bthink[\s\-]+pad\b", re.I), "thinkpad"),
    (re.compile(r"\bidea[\s\-]+pad\b", re.I), "ideapad"),
    (re.compile(r"\bvivo[\s\-]+book\b", re.I), "vivobook"),
    (re.compile(r"\bzen[\s\-]+book\b", re.I), "zenbook"),
    (re.compile(r"\bsmart[\s\-]+watch(es)?\b", re.I), r"smartwatch\1"),
    (re.compile(r"\bred[\s\-]+mi\b", re.I), "redmi"),
    (re.compile(r"\breal[\s\-]+me\b", re.I), "realme"),
    (re.compile(r"\bsam[\s\-]+sung\b", re.I), "samsung"),
    (re.compile(r"\bplay[\s\-]+station\b", re.I), "playstation"),
    (re.compile(r"\bpower[\s\-]+bank(s)?\b", re.I), r"powerbank\1"),
    (re.compile(r"\blap[\s\-]+top(s)?\b", re.I), r"laptop\1"),
    (re.compile(r"\bhead[\s\-]+phone(s)?\b", re.I), r"headphone\1"),
    (re.compile(r"\bear[\s\-]+bud(s)?\b", re.I), r"earbud\1"),
    (re.compile(r"\bear[\s\-]+phone(s)?\b", re.I), r"earphone\1"),
    (re.compile(r"\bt[\s]+shirt(s)?\b", re.I), r"t-shirt\1"),
]

_TYPO_MAP = {
    "jense": "jeans", "jeens": "jeans", "jens": "jeans", "jaens": "jeans", "jeanz": "jeans",
    "shrit": "shirt", "shart": "shirt", "tshrit": "tshirt", "t-shrit": "t-shirt",
    "jaket": "jacket", "jackets": "jackets", "hoddie": "hoodie", "huddie": "hoodie",
    "leptop": "laptop", "laptp": "laptop", "labtop": "laptop", "lapto": "laptop",
    "fone": "phone", "phne": "phone", "mobail": "mobile", "mobil": "mobile", "smartphne": "smartphone",
    "iphne": "iphone", "iphon": "iphone", "ipone": "iphone", "iphones": "iphone",
    "samsng": "samsung", "samsang": "samsung", "samgung": "samsung", "sumsung": "samsung",
    "onepls": "oneplus", "macbok": "macbook", "mackbook": "macbook",
    "hedphone": "headphone", "hedphones": "headphones", "headfone": "headphone",
    "earphne": "earphone", "erbuds": "earbuds", "airpod": "airpods", "earpod": "earbuds",
    "shose": "shoes", "shooes": "shoes", "shoez": "shoes", "sneekers": "sneakers", "snikers": "sneakers",
    "wach": "watch", "smartwach": "smartwatch", "camra": "camera", "cemera": "camera",
    "friz": "fridge", "refregerator": "refrigerator", "refridgerator": "refrigerator",
    "televison": "television", "parfume": "perfume", "perfum": "perfume",
    "kurtha": "kurta", "sari": "saree", "trowser": "trouser", "undr": "under", "belw": "below",
    "mackup": "makeup", "makup": "makeup", "makekup": "makeup",
    "skincreer": "skincare", "skincere": "skincare", "skincaer": "skincare", "skincar": "skincare",
    "sunscren": "sunscreen", "suncreen": "sunscreen", "sunscrem": "sunscreen",
    "moisturiser": "moisturizer", "moisturizer": "moisturizer", "moisturising": "moisturizing",
    "foundaton": "foundation", "lipstik": "lipstick", "eyelner": "eyeliner", "mascra": "mascara",
    "concealor": "concealer", "shampo": "shampoo", "conditoner": "conditioner",
}

_SHOPPING_VOCAB = sorted(set(_TYPO_MAP.values()) | {
    "laptop", "laptops", "notebook", "macbook", "thinkpad", "ideapad", "vivobook", "inspiron", "zenbook",
    "smartphone", "smartphones", "mobile", "mobiles", "phone", "phones", "iphone", "galaxy",
    "oneplus", "redmi", "xiaomi", "realme", "vivo", "oppo", "motorola", "pixel", "nothing", "poco", "iqoo",
    "headphones", "headphone", "earphones", "earphone", "earbuds", "airpods", "headset", "neckband",
    "smartwatch", "watch", "watches", "tablet", "tablets", "ipad", "television", "smart",
    "jeans", "denim", "shirt", "shirts", "tshirt", "t-shirt", "trouser", "trousers", "pants",
    "jacket", "jackets", "hoodie", "hoodies", "sweater", "sweatshirt", "kurta", "kurti", "saree",
    "dress", "dresses", "skirt", "shorts", "blazer", "coat", "chino", "chinos", "jogger", "joggers",
    "shoes", "shoe", "sneakers", "sneaker", "footwear", "sandal", "sandals", "loafer", "boots",
    "camera", "dslr", "mirrorless", "gopro", "playstation", "xbox", "nintendo", "console",
    "refrigerator", "fridge", "washing", "machine", "microwave", "conditioner", "vacuum", "fryer",
    "perfume", "fragrance", "serum", "sunscreen", "shampoo", "lipstick", "moisturizer", "cleanser",
    "makeup", "skincare", "foundation", "concealer", "eyeliner", "kajal", "mascara", "blush", "primer", "toner", "lotion",
    "lakme", "maybelline", "loreal", "cetaphil", "minimalist", "nivea", "garnier", "mamaearth", "plum", "nykaa",
    "speaker", "soundbar", "monitor", "keyboard", "mouse", "charger", "backpack", "bag", "wallet",
    "zara", "nike", "adidas", "puma", "reebok", "skechers", "bata", "woodland", "levis", "snitch",
    "apple", "dell", "lenovo", "asus", "acer", "samsung", "sony", "boat", "fossil", "casio", "titan",
    "bose", "sennheiser", "marshall", "logitech", "keychron", "garmin", "amazfit", "google",
    "canon", "nikon", "philips", "dyson", "whirlpool", "godrej", "under", "below", "budget", "gaming",
})

_NON_CORRECT_WORDS = {
    "the", "and", "for", "with", "from", "best", "good", "top", "new", "mens", "men", "women",
    "womens", "boys", "girls", "kids", "black", "white", "blue", "red", "grey", "green", "pink",
    "slim", "regular", "baggy", "wide", "high", "low", "mini", "pro", "max", "plus", "ultra",
    "air", "lite", "core", "gen", "sale", "deal", "buy", "now", "wait", "price", "cheap", "review",
}


def correct_shopping_query(query: str) -> tuple[str, bool]:
    """Fast (<1ms) compound-word normalization and typo correction for shopping queries."""
    if not query:
        return "", False
    normalized = query.strip()
    changed = False
    for pattern, repl in _COMPOUND_PATTERNS:
        new_norm = pattern.sub(repl, normalized)
        if new_norm != normalized:
            normalized = new_norm
            changed = True

    tokens = re.findall(r"[A-Za-z0-9\-\+&']+|[^\w\s]+|\s+", normalized)
    out = []
    vocab_set = set(_SHOPPING_VOCAB)
    for tok in tokens:
        low = tok.lower()
        if not tok.isalpha() or len(low) < 4 or low in vocab_set or low in _NON_CORRECT_WORDS:
            out.append(tok)
            continue
        if low in _TYPO_MAP:
            out.append(_TYPO_MAP[low])
            changed = True
            continue
        matches = get_close_matches(low, _SHOPPING_VOCAB, n=1, cutoff=0.78)
        if matches and matches[0] != low:
            out.append(matches[0])
            changed = True
        else:
            out.append(tok)
    corrected = "".join(out).strip()
    return corrected, changed



class WatsonxService:
    # Keep LLM output aligned with the product catalogue's canonical categories.
    _CATEGORY_MAP = {
        "laptops": "laptop", "notebook": "laptop", "notebooks": "laptop",
        "phones": "smartphone", "phone": "smartphone", "mobile": "smartphone",
        "mobiles": "smartphone", "smartphones": "smartphone", "cellphone": "smartphone",
        "headphone": "headphones", "earphone": "headphones", "earphones": "headphones",
        "earbud": "headphones", "earbuds": "headphones", "audio": "headphones",
        "tv": "television", "tvs": "television", "televisions": "television",
        "tablet": "tablet", "tablets": "tablet", "ipad": "tablet",
        "shoes": "footwear", "shoe": "footwear", "sneakers": "footwear", "sneaker": "footwear",
        "watch": "smartwatch", "watches": "smartwatch", "smartwatches": "smartwatch",
        "apparel": "clothing", "fashion": "clothing", "clothes": "clothing",
        "garment": "clothing", "garments": "clothing", "menswear": "clothing", "womenswear": "clothing",
        "jeans": "clothing", "denim": "clothing", "shirt": "clothing", "shirts": "clothing",
        "t-shirt": "clothing", "tshirt": "clothing", "jacket": "clothing", "jackets": "clothing",
        "dress": "clothing", "dresses": "clothing", "kurta": "clothing", "hoodie": "clothing",
        "cameras": "camera", "perfume": "beauty", "perfumes": "beauty", "skincare": "beauty",
        "makeup": "beauty", "cosmetics": "beauty", "gaming chair": "furniture",
        "book": "books", "appliance": "home_appliance", "appliances": "home_appliance",
    }
    _USE_CASE_SPEC_KEYS = {"purpose", "use_case", "usecase", "usage", "intended_use"}

    _VISION_MODELS = (
        "meta-llama/llama-4-maverick-17b-128e-instruct-fp8",
        "mistralai/mistral-small-3-1-24b-instruct-2503",
    )

    def __init__(self):
        self.client = None
        self.demo_mode = True
        self._model_cache = {}
        self._authenticator = None
        self._initialize()

    def _initialize(self):
        if not is_service_allowed("watsonx_ai"):
            logger.info("watsonx.ai not configured — using demo mode fallback")
            return
        try:
            from ibm_watsonx_ai import APIClient
            wml_credentials = {
                "url": settings.IBM_WATSONX_URL,
                "apikey": settings.IBM_WATSONX_API_KEY,
            }
            self.client = APIClient(wml_credentials)
            self.demo_mode = False
            logger.info("IBM watsonx.ai initialised successfully")
        except Exception as exc:
            logger.warning("IBM watsonx.ai init failed: %s — using demo fallback", exc)
            self.demo_mode = True

    # ── Intent extraction ──────────────────────────────────────────────────────

    @staticmethod
    def _extract_first_json(text: str) -> Optional[dict]:
        """Extract the first valid JSON object from an LLM response, ignoring trailing prose."""
        if not text:
            return None
        idx = text.find("{")
        while idx != -1:
            try:
                obj, _ = json.JSONDecoder().raw_decode(text, idx)
                if isinstance(obj, dict):
                    return obj
            except Exception:
                pass
            idx = text.find("{", idx + 1)
        return None

    def extract_intent(self, query: str) -> dict:
        # Run fast deterministic NLP + typo correction first (<1ms); only hit LLM when category & brands are ambiguous.
        fast = self._demo_intent(query)
        if not self.demo_mode and not fast.get("category") and not fast.get("brands"):
            try:
                search_text = fast.get("corrected_query") or query
                prompt = (
                    "You are a shopping intent extraction system.\n"
                    "Extract structured shopping intent from the query below.\n"
                    "Return ONLY a valid JSON object with fields:\n"
                    "category (string|null), budget (number|null), currency (string, default 'INR'), brands (list of strings),\n"
                    "specifications (dict), use_cases (list of strings), priorities (list of strings),\n"
                    "urgency ('high'|'normal'|'low'), sustainability_preference (bool), raw_query (string).\n\n"
                    f"Query: {search_text}\n\nJSON:"
                )
                response = self._call_model(prompt, max_tokens=200, timeout_sec=3.5)
                result = self._extract_first_json(response)
                if result:
                    result["raw_query"] = query
                    if fast.get("corrected_query"):
                        result["corrected_query"] = fast["corrected_query"]
                    return self._normalise_intent(result)
            except Exception as exc:
                logger.warning("watsonx intent extraction failed: %s", exc)
        return self._normalise_intent(fast)

    @classmethod
    def _normalise_intent(cls, intent: dict) -> dict:
        """Normalise permissive LLM JSON before it reaches search/scoring."""
        category = intent.get("category")
        if isinstance(category, str) and category.strip():
            canonical = category.lower().strip()
            intent["category"] = cls._CATEGORY_MAP.get(canonical, canonical)
        else:
            intent["category"] = None

        # Coerce currency safely (LLM sometimes returns null)
        currency = intent.get("currency")
        intent["currency"] = str(currency).strip() if isinstance(currency, str) and currency.strip() else "INR"

        # Coerce budget safely
        budget = intent.get("budget")
        if budget is not None and not isinstance(budget, (int, float)):
            try:
                budget = float(re.sub(r"[^\d.]", "", str(budget)))
            except (ValueError, TypeError):
                budget = None
        intent["budget"] = float(budget) if isinstance(budget, (int, float)) and budget > 0 else None

        # Coerce list fields safely
        for list_key in ("brands", "priorities"):
            val = intent.get(list_key)
            if isinstance(val, str) and val.strip():
                intent[list_key] = [val.strip()]
            elif isinstance(val, list):
                intent[list_key] = [str(x).strip() for x in val if x is not None and str(x).strip()]
            else:
                intent[list_key] = []

        specifications = intent.get("specifications")
        if not isinstance(specifications, dict):
            intent["specifications"] = {}
            specifications = intent["specifications"]
        else:
            intent["specifications"] = {str(k): v for k, v in specifications.items() if v is not None}
            specifications = intent["specifications"]

        use_cases = intent.get("use_cases")
        if isinstance(use_cases, list):
            use_cases = [str(x).strip() for x in use_cases if x is not None and str(x).strip()]
        elif isinstance(use_cases, str) and use_cases.strip():
            use_cases = [use_cases.strip()]
        else:
            use_cases = []

        # Models occasionally place the use case in specifications. Promote it
        # so product search and recommendation scoring can actually use it.
        for key in list(specifications):
            if key.lower().strip() not in cls._USE_CASE_SPEC_KEYS:
                continue
            value = specifications.pop(key)
            values = value if isinstance(value, list) else [value]
            use_cases.extend(str(item).strip() for item in values if item is not None and str(item).strip())

        intent["use_cases"] = list(dict.fromkeys(use_cases))

        urgency = str(intent.get("urgency") or "normal").lower().strip()
        intent["urgency"] = urgency if urgency in ("high", "normal", "low") else "normal"
        intent["sustainability_preference"] = bool(intent.get("sustainability_preference", False))
        intent["raw_query"] = str(intent.get("raw_query") or "")
        cq = intent.get("corrected_query")
        intent["corrected_query"] = str(cq).strip() if isinstance(cq, str) and cq.strip() else None
        return intent

    def _demo_intent(self, query: str) -> dict:
        corrected, was_corrected = correct_shopping_query(query)
        ql = (corrected or query).lower()
        intent = {
            "category": None, "budget": None, "currency": "INR",
            "brands": [], "specifications": {}, "use_cases": [],
            "priorities": [], "urgency": "normal",
            "sustainability_preference": False, "raw_query": query,
            "corrected_query": corrected if was_corrected else None,
        }
        # Category — order matters: accessories/audio before device names (so "iPhone 17 Pro case" -> accessories)
        has_earbud_cue = any(w in ql for w in ["headphone", "earphone", "earbud", "earbuds", "airpods", "headset", "neckband", "tws", "wh-1000", "wh1000", "xm4", "xm5", "quietcomfort"])
        accessory_pattern = r"\b(?:backpack|laptop bag|charger|adapter|powerbank|power bank|keyboard|mouse|speaker|soundbar|monitor|webcam|tempered glass|screen protector|screen guard|back cover|phone case|magsafe case|bumper case|watch strap|sleeve|cable)\b"
        if has_earbud_cue:
            intent["category"] = "headphones"
        elif re.search(accessory_pattern, ql) or (
            re.search(r"\b(?:case|cover)\b", ql) and not re.search(r"\b(?:suitcase|briefcase)\b", ql)
        ):
            intent["category"] = "accessories"
        elif any(w in ql for w in ["laptop", "notebook", "macbook", "thinkpad", "ideapad", "vivobook", "pavilion", "zenbook", "inspiron", "victus", "omnibook", "chromebook", "yoga", "legion", "elitebook", "alienware", "swift", "nitro", "predator"]):
            intent["category"] = "laptop"
        elif any(w in ql for w in ["smartphone", "mobile phone", "iphone", "galaxy s", "galaxy z", "galaxy a", "galaxy m", "oneplus", "redmi", "poco", "iqoo", "pixel", "nothing phone", "5g phone", "honor", "tecno", "infinix", "lava"]):
            intent["category"] = "smartphone"
        elif re.search(r"\b(?:phone|mobile)\b", ql) and not has_earbud_cue:
            intent["category"] = "smartphone"
        elif any(w in ql for w in ["tablet", "ipad"]):
            intent["category"] = "tablet"
        elif any(w in ql for w in ["tv", "television", "qled", "oled tv", "smart tv"]):
            intent["category"] = "television"
        elif any(w in ql for w in ["shoe", "sneaker", "footwear", "running shoe", "sandal", "loafer", "boot"]) and not re.search(r"\bshoe\s*(?:rack|stand|polish|box|dryer|dehumidifier)\b", ql):
            intent["category"] = "footwear"
        elif any(w in ql for w in ["smartwatch", "watch"]):
            intent["category"] = "smartwatch"
        elif re.search(r"\b(?:jeans|denim|shirt|t-?shirt|tshirt|trouser|trousers|pants|chino|chinos|jogger|joggers|jacket|hoodie|sweatshirt|sweater|kurta|kurti|saree|dress|skirt|shorts|blazer|coat|clothing|apparel|fashion|outfit)\b", ql):
            intent["category"] = "clothing"
        elif re.search(r"\b(?:camera|dslr|mirrorless|gopro)\b", ql):
            intent["category"] = "camera"
        elif re.search(r"\b(?:gaming chair|office chair|ergonomic chair|study table|office desk|bookshelf|sofa|recliner|furniture)\b", ql):
            intent["category"] = "furniture"
        elif re.search(r"\b(?:playstation|ps5|xbox|nintendo|gaming console)\b", ql):
            intent["category"] = "gaming"
        elif re.search(r"\b(?:perfume|fragrance|skincare|makeup|cosmetics|serum|sunscreen|shampoo|conditioner|lipstick|lip gloss|lip balm|foundation|concealer|eyeliner|kajal|mascara|blush|primer|compact|highlighter|nail polish|moisturizer|moisturiser|moisturizing|moisturising|cleanser|face wash|body wash|lotion|face cream|day cream|night cream|toner|scrub)\b", ql):
            intent["category"] = "beauty"
        elif re.search(r"\b(?:book|books|novel|hardcover|hardback|paperback|textbook)\b", ql):
            intent["category"] = "books"
        elif re.search(r"\b(?:washing machine|refrigerator|fridge|freezer|microwave|air conditioner|split ac|window ac|inverter ac|\d(?:\.\d)?\s*ton\s*ac|air fryer|water purifier|vacuum|mixer|grinder|geyser)\b", ql):
            intent["category"] = "home_appliance"
        # Brands
        brand_map = {
            "apple": "Apple", "macbook": "Apple", "iphone": "Apple", "ipad": "Apple", "airpods": "Apple", "imac": "Apple",
            "google": "Google", "pixel": "Google",
            "dell": "Dell", "xps": "Dell", "inspiron": "Dell", "alienware": "Dell",
            "hp": "HP", "pavilion": "HP", "victus": "HP", "spectre": "HP", "envy": "HP", "omnibook": "HP",
            "lenovo": "Lenovo", "thinkpad": "Lenovo", "ideapad": "Lenovo", "legion": "Lenovo",
            "asus": "ASUS", "vivobook": "ASUS", "zenbook": "ASUS", "rog": "ASUS",
            "acer": "Acer", "aspire": "Acer", "nitro": "Acer", "predator": "Acer",
            "msi": "MSI",
            "samsung": "Samsung", "galaxy": "Samsung",
            "oneplus": "OnePlus", "nord": "OnePlus",
            "realme": "Realme",
            "redmi": "Xiaomi", "xiaomi": "Xiaomi", "poco": "Xiaomi",
            "vivo": "Vivo", "oppo": "Oppo", "iqoo": "iQOO",
            "motorola": "Motorola", "moto": "Motorola",
            "nothing": "Nothing", "cmf": "Nothing",
            "sony": "Sony", "bravia": "Sony", "playstation": "Sony", "ps5": "Sony",
            "bose": "Bose", "sennheiser": "Sennheiser", "marshall": "Marshall",
            "jbl": "JBL", "boat": "boAt", "airdopes": "boAt",
            "noise": "Noise", "fire-boltt": "Fire-Boltt", "amazfit": "Amazfit", "garmin": "Garmin",
            "lg": "LG", "nike": "Nike", "adidas": "Adidas",
            "zara": "Zara", "h&m": "H&M", "levis": "Levi's", "levi's": "Levi's",
            "puma": "Puma", "reebok": "Reebok", "skechers": "Skechers", "bata": "Bata",
            "woodland": "Woodland", "allen solly": "Allen Solly", "peter england": "Peter England",
            "us polo": "U.S. Polo Assn.", "wrangler": "Wrangler", "pepe jeans": "Pepe Jeans",
            "jack & jones": "Jack & Jones", "mufti": "Mufti", "roadster": "Roadster",
            "hrx": "HRX", "wrogn": "Wrogn", "fossil": "Fossil", "casio": "Casio", "titan": "Titan",
            "canon": "Canon", "nikon": "Nikon", "gopro": "GoPro",
            "honor": "Honor", "tecno": "Tecno", "infinix": "Infinix", "lava": "Lava",
            "lakme": "Lakme", "lakmé": "Lakme", "maybelline": "Maybelline", "loreal": "L'Oreal",
            "l'oreal": "L'Oreal", "cetaphil": "Cetaphil", "minimalist": "Minimalist",
            "nivea": "Nivea", "garnier": "Garnier", "mamaearth": "Mamaearth",
            "plum": "Plum", "nykaa": "Nykaa", "foxtale": "Foxtale", "wishcare": "WishCare",
            "vaseline": "Vaseline", "campus": "Campus",
            "philips": "Philips", "dyson": "Dyson", "logitech": "Logitech", "keychron": "Keychron",
        }
        detected_brands = []
        for kw, bname in brand_map.items():
            if re.search(rf"\b{re.escape(kw)}\b", ql) and bname not in detected_brands:
                detected_brands.append(bname)
        if re.search(r"\bmi\s+(?:tv|phone|pad|band|watch|powerbank|laptop)\b", ql) and "Xiaomi" not in detected_brands:
            detected_brands.append("Xiaomi")
        intent["brands"] = detected_brands
        # Budget (supports ₹50,000, ₹1,20,000, 50k, 1.5 lakh, around 60000)
        m = re.search(r"(?:under|below|within|upto|around|approx|near|budget|₹|rs\.?|inr)\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(k|lakh|lac)?\b", ql)
        if not m:
            m = re.search(r"\b(\d+(?:\.\d+)?)\s*(k|lakh|lac)\b", ql)
        if m:
            val_str = m.group(1).replace(",", "")
            try:
                num = float(val_str)
                unit = (m.group(2) or "").lower()
                if unit == "k":
                    num *= 1000
                elif unit in ("lakh", "lac"):
                    num *= 100000
                intent["budget"] = num
            except ValueError:
                pass
        # RAM
        m2 = re.search(r"(\d+)\s*gb\s*ram", ql)
        if m2:
            intent["specifications"]["ram"] = f"{m2.group(1)}GB"
        # Priorities
        for kw, prio in [("battery", "battery"), ("performance", "performance"),
                          ("lightweight", "portability"), ("light weight", "portability"),
                          ("camera", "camera"), ("display", "display"),
                          ("cheap", "price"), ("budget", "price"), ("cheaper", "price")]:
            if kw in ql and prio not in intent["priorities"]:
                intent["priorities"].append(prio)
        # Sustainability
        if any(w in ql for w in ["sustainable", "eco", "green"]):
            intent["sustainability_preference"] = True
        # Use cases
        for kw, uc in [("ai/ml", "AI/ML"), ("machine learning", "AI/ML"), ("coding", "coding"),
                        ("programming", "coding"), ("student", "students"), ("college", "students"),
                        ("data science", "AI/ML"), ("gaming", "gaming"),
                        ("video edit", "video editing"), ("office", "productivity")]:
            if kw in ql and uc not in intent["use_cases"]:
                intent["use_cases"].append(uc)
        # Urgency
        if any(w in ql for w in ["urgent", "asap", "today", "immediately"]):
            intent["urgency"] = "high"
        elif any(w in ql for w in ["not urgent", "can wait", "no hurry"]):
            intent["urgency"] = "low"
        return intent

    # ── Recommendation explanation ─────────────────────────────────────────────

    def generate_recommendation_explanation(self, product: dict, intent: dict) -> dict:
        if self.demo_mode:
            return self._demo_explanation(product, intent)
        try:
            prompt = (
                "You are a shopping recommendation explainer.\n"
                "Return ONLY JSON with: why (list), trade_offs (list), "
                "confidence (0-100), evidence (list).\n\n"
                f"Product: {product.get('product_name')} "
                f"Price: {product.get('price')} {product.get('currency')}\n"
                f"Rating: {product.get('rating')} Specs: {product.get('specifications')}\n"
                f"Intent: {intent}\n\nJSON:"
            )
            response = self._call_model(prompt, max_tokens=300)
            parsed = self._extract_first_json(response)
            if parsed:
                return {
                    "why": [str(x) for x in (parsed.get("why") or []) if x][:5] or ["Strong match for your query"],
                    "trade_offs": [str(x) for x in (parsed.get("trade_offs") or []) if x][:3],
                    "confidence": float(parsed.get("confidence") or 80.0),
                    "evidence": [str(x) for x in (parsed.get("evidence") or []) if x][:5],
                }
        except Exception as exc:
            logger.warning("watsonx explanation failed: %s", exc)
        return self._demo_explanation(product, intent)

    def _demo_explanation(self, product: dict, intent: dict) -> dict:
        why, trade_offs = [], []
        budget = intent.get("budget")
        price = float(product.get("price") or 0)
        rev_count = int(product.get("review_count") or 0)
        rating = float(product.get("rating") or 0)
        discount = float(product.get("discount") or 0)
        specs = product.get("specifications") or {}
        blob = f"{product.get('product_name', '')} {specs}".lower()
        use_cases = [str(u).lower() for u in (intent.get("use_cases") or [])]

        if budget and price and price <= budget:
            saved = budget - price
            if saved >= 5000:
                why.append(f"Fits comfortably in your ₹{budget:,.0f} budget (saves ₹{saved:,.0f})")
            else:
                why.append(f"Fits your budget of ₹{budget:,.0f}")
        if specs.get("processor"):
            why.append(f"Powered by {specs['processor']}")
        if specs.get("ram"):
            why.append(f"Includes {specs['ram']} RAM" + (f" & {specs['storage']}" if specs.get("storage") else ""))
        elif specs.get("storage"):
            why.append(f"Storage: {specs['storage']}")

        if any(k in use_cases for k in ["ai/ml", "gaming", "video editing", "coding"]):
            if "16gb" in blob or "24gb" in blob or "32gb" in blob:
                why.append("16GB+ memory handles multitasking, IDEs & datasets cleanly")
            elif "8gb" in blob:
                trade_offs.append("8GB RAM may feel tight under heavy AI/ML workloads compared to 16GB")
            if any(w in blob for w in ["celeron", "pentium", "n4020", "n4100", "n4500"]):
                trade_offs.append("Entry-level CPU — better suited for basic browsing than AI/ML or coding")
            if any(w in blob for w in ["rtx", "gtx", "nvidia"]):
                why.append("Dedicated NVIDIA GPU accelerates ML & 3D workloads")

        if rating >= 4.0 and rev_count >= 5:
            why.append(f"Customer rating {rating}/5 across {rev_count} verified reviews")
        elif rev_count == 0:
            trade_offs.append("New listing with 0 verified reviews yet")
        if product.get("review_trust_score", 0) >= 75:
            why.append(f"Verified review trust score ({product['review_trust_score']:.0f}/100)")
        if 10 <= discount <= 60:
            why.append(f"Genuine {discount:.0f}% discount off listed MRP")
        elif discount >= 80:
            trade_offs.append(f"Verify MRP carefully ({discount:.0f}% listed markdown)")

        if not why:
            why.append("Strong verified hardware & category match for your query")
        if rating < 4.2 and not trade_offs:
            trade_offs.append("Moderate user rating — check seller & warranty terms")
        confidence = float(min(95, 68 + len(why) * 5))
        return {"why": why[:4], "trade_offs": trade_offs[:3], "confidence": confidence, "evidence": why[:4]}

    # ── Image analysis ─────────────────────────────────────────────────────────

    def _get_iam_token(self) -> Optional[str]:
        if not settings.IBM_WATSONX_API_KEY:
            return None
        try:
            if self._authenticator is None:
                from ibm_cloud_sdk_core.authenticators import IAMAuthenticator
                self._authenticator = IAMAuthenticator(settings.IBM_WATSONX_API_KEY)
            return self._authenticator.token_manager.get_token()
        except Exception as exc:
            logger.warning("IAM token fetch failed: %s", exc)
            return None

    @staticmethod
    def _prepare_image_b64(image_bytes: bytes) -> str:
        """Validate, orient via EXIF, normalize to RGB, resize <=1024px, and return JPEG base64."""
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(image_bytes)) as raw_img:
            raw_img.load()
            raw_img = ImageOps.exif_transpose(raw_img)
            if raw_img.mode in ("RGBA", "LA", "P"):
                rgba = raw_img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                img = bg
            else:
                img = raw_img.convert("RGB")
            max_dim = 1024
            if max(img.size) > max_dim:
                img.thumbnail((max_dim, max_dim))
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=88)
            return base64.b64encode(out.getvalue()).decode("ascii")

    def _call_vision_model(self, image_b64: str, description: Optional[str] = None) -> Optional[dict]:
        """Identify the exact product in an image via watsonx.ai multimodal chat API."""
        token = self._get_iam_token()
        if not token or not settings.IBM_WATSONX_PROJECT_ID:
            return None

        hint_line = f"User hint (optional): {description.strip()}\n" if description and description.strip() else ""
        prompt = (
            "You are a visual product recognition engine for an Indian e-commerce shopping assistant.\n"
            "Look carefully at the uploaded image (camera bump/plateau shape, color finish, logo, design, labels, silhouette, packaging, visible text).\n"
            "Note modern 2025-2026 flagship cues: e.g., iPhone 17 Pro / Pro Max has a wide full-width horizontal rear camera plateau (including Cosmic Orange / Deep Blue / Silver), whereas iPhone 15/16 Pro has a smaller square corner bump.\n"
            f"{hint_line}"
            "Identify the exact product shown as specifically as possible.\n"
            "Return ONLY a single valid JSON object with these keys:\n"
            '- "product_name": exact brand and model name (e.g. "Apple iPhone 17 Pro", "Samsung Galaxy S24 Ultra", "Sony WH-1000XM5", "Nike Air Force 1", "Apple MacBook Air M3")\n'
            '- "brand": brand name string or null\n'
            '- "category": one of ["smartphone","laptop","headphones","smartwatch","tablet","television","camera","gaming","footwear","clothing","beauty","home_appliance","books","accessories"]\n'
            '- "search_query": concise 3-6 word retail search query to find this exact product\n'
            '- "confidence": float 0.0 to 1.0 (use < 0.35 if blurry, blank, or not a retail product)\n\n'
            "JSON:"
        )
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        endpoint = f"{settings.IBM_WATSONX_URL.rstrip('/')}/ml/v1/text/chat?version=2024-03-14"

        for model_id in self._VISION_MODELS:
            payload = {
                "model_id": model_id,
                "project_id": settings.IBM_WATSONX_PROJECT_ID,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                    ],
                }],
                "max_tokens": 180,
                "temperature": 0.0,
            }
            try:
                resp = httpx.post(endpoint, headers=headers, json=payload, timeout=12.0)
                if resp.status_code != 200:
                    logger.warning("Vision model %s returned %s: %s", model_id, resp.status_code, resp.text[:200])
                    continue
                choices = resp.json().get("choices") or []
                content = ((choices[0].get("message") or {}).get("content") or "") if choices else ""
                parsed = self._extract_first_json(content)
                if parsed and parsed.get("search_query"):
                    return parsed
            except Exception as exc:
                logger.warning("Vision model %s call failed: %s", model_id, exc)
        return None

    @staticmethod
    def _clean_filename_hint(filename: Optional[str]) -> str:
        if not filename:
            return ""
        stem = os.path.splitext(os.path.basename(filename))[0]
        # Strip camera/screenshot boilerplate prefixes & pure timestamps/hashes
        cleaned = re.sub(r"\b(?:img|dsc|pxl|screenshot|whatsapp|image|photo|download|unnamed|file|snap|pic)\b", " ", stem, flags=re.I)
        cleaned = re.sub(r"[_\-\.]+", " ", cleaned)
        cleaned = re.sub(r"\b\d{6,}\b", " ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()

    def analyze_image(
        self,
        description: Optional[str] = None,
        image_bytes: Optional[bytes] = None,
        filename: Optional[str] = None,
    ) -> dict:
        """Analyse an uploaded product image using Vision AI + optional text/filename cues."""
        image_b64: Optional[str] = None
        if image_bytes is not None:
            try:
                image_b64 = self._prepare_image_b64(image_bytes)
            except Exception as exc:
                logger.warning("Invalid uploaded image: %s", exc)
                return {"confidence": 0.1, "suggested_query": "", "category": None, "brand": None}

        # Layer 1: Real multimodal Vision AI on the actual image pixels
        if not self.demo_mode and image_b64:
            vision = self._call_vision_model(image_b64, description=description)
            if vision:
                conf = float(vision.get("confidence") or 0.85)
                raw_sq = str(vision.get("search_query") or vision.get("product_name") or "").strip()
                norm_sq, _ = correct_shopping_query(raw_sq)
                suggested_q = norm_sq or raw_sq
                brand = vision.get("brand")
                cat = vision.get("category")
                if isinstance(cat, str) and cat.strip():
                    cat = self._CATEGORY_MAP.get(cat.lower().strip(), cat.lower().strip())
                else:
                    cat = None
                generic_bad = {"product", "electronics", "item", "unknown", "best laptop and electronics"}
                if suggested_q and suggested_q.lower() not in generic_bad and conf >= 0.4:
                    return {
                        "confidence": min(0.99, max(0.4, conf)),
                        "suggested_query": suggested_q,
                        "product_name": str(vision.get("product_name") or suggested_q),
                        "brand": str(brand).strip() if brand else None,
                        "category": cat,
                        "vision_used": True,
                        "hints": f"{description or ''} {filename or ''}".strip().lower(),
                    }
                if conf < 0.4:
                    return {
                        "confidence": conf,
                        "suggested_query": "",
                        "brand": None,
                        "category": None,
                        "vision_used": True,
                    }

        # Layer 2: Offline / demo_mode / Vision-API fallback using description + meaningful filename tokens
        desc_clean = (description or "").strip()
        file_hint = self._clean_filename_hint(filename)
        combined = f"{desc_clean} {file_hint}".strip()
        norm_combined, _ = correct_shopping_query(combined)
        probe = (norm_combined or combined).strip()

        if probe:
            intent_probe = self._demo_intent(probe)
            if desc_clean and len(desc_clean) >= 3:
                norm_desc, _ = correct_shopping_query(desc_clean)
                return {
                    "confidence": 0.85,
                    "suggested_query": norm_desc or desc_clean,
                    "brand": (intent_probe.get("brands") or [None])[0],
                    "category": intent_probe.get("category"),
                    "vision_used": False,
                    "hints": probe.lower(),
                }
            if intent_probe.get("brands") or intent_probe.get("category"):
                return {
                    "confidence": 0.78,
                    "suggested_query": probe,
                    "brand": (intent_probe.get("brands") or [None])[0],
                    "category": intent_probe.get("category"),
                    "vision_used": False,
                    "hints": probe.lower(),
                }

        return {
            "confidence": 0.25,
            "suggested_query": "",
            "brand": None,
            "category": None,
            "vision_used": False,
            "hints": combined.lower(),
        }

    # ── Chat ───────────────────────────────────────────────────────────────────

    def chat_response(self, message: str, context: dict) -> str:
        ml = (message or "").lower().strip()
        matches = (context or {}).get("matched_products") or []
        tokens = set(re.findall(r"[a-z0-9]+", ml))

        # Instant, 100%-exact verified replies (<5ms) for greetings, price lookups, comparisons, specs, and timing
        is_exact_lookup = bool(
            (not matches and (ml in {"hi", "hello", "hey", "hii", "namaste", "help", "start"} or any(w in ml for w in ["should i buy", "buy now", "wait", "sale", "price", "review", "compare", "recommend"])))
            or (matches and (tokens & {"compare", "vs", "versus", "price", "prices", "cheap", "cheaper", "cost", "store", "stores", "site", "sites", "ram", "storage", "processor", "cpu", "spec", "specs", "wait", "now"}))
        )
        if self.demo_mode or is_exact_lookup:
            return self._demo_chat(message, context)

        try:
            catalog_ctx = context.get("catalog_context", "None")
            budget_note = f"User Budget: ₹{context['budget']:,.0f}\n" if context.get("budget") else ""
            sys_msg = (
                "You are IntelliShop AI, a concise, accurate Indian shopping assistant. "
                "Answer ONLY what the user asked in 2-4 clean markdown bullet points using ONLY verified prices (₹) and specs given below. "
                "Never invent prices, specs, or meta-notes, and keep replies under 110 words."
            )
            prompt = (
                "<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\n"
                f"{sys_msg}<|eot_id|>"
                "<|start_header_id|>user<|end_header_id|>\n\n"
                f"{budget_note}"
                f"Verified Products:\n{catalog_ctx}\n\n"
                f"Conversation Summary: {context.get('summary', 'None')}\n\n"
                f"User Question: {message}<|eot_id|>"
                "<|start_header_id|>assistant<|end_header_id|>\n\n"
            )
            reply = self._call_model(prompt, max_tokens=180, temperature=0.15, timeout_sec=5.0)
            if reply and reply.strip():
                cleaned = re.split(r"(?:\n\s*\(?Note:|->\s*Incorrect|<\|eot_id\|>)", reply, maxsplit=1)[0].strip()
                if cleaned:
                    return cleaned
        except Exception as exc:
            logger.info("watsonx chat fast-fallback triggered (%s)", exc)
        return self._demo_chat(message, context)

    def _demo_chat(self, message: str, context: dict) -> str:
        ml = message.lower()
        matches = (context or {}).get("matched_products") or []
        if matches:
            top = matches[0]
            # Answer the specific question type directly instead of generic dump
            if len(matches) >= 2 and any(w in ml for w in ["compare", "vs", "versus", "difference", "better"]):
                a, b = matches[0], matches[1]
                pa = float(a.get("price") or 0)
                pb = float(b.get("price") or 0)
                cheaper = a if pa <= pb else b
                other = b if cheaper is a else a
                diff = abs(pa - pb)
                lines = [
                    f"**Direct Comparison:** **{cheaper['product_name']}** (₹{float(cheaper.get('price') or 0):,.0f}) saves **₹{diff:,.0f}** vs **{other['product_name']}** (₹{float(other.get('price') or 0):,.0f}).",
                    "",
                ]
                for idx, m in enumerate(matches[:3], 1):
                    specs = m.get("specifications") or {}
                    spec_str = ", ".join(f"{k}: {v}" for k, v in list(specs.items())[:3] if v) or "Standard specs"
                    lines.append(
                        f"{idx}. **{m['product_name']}** — **₹{m['price']:,.0f}** | {spec_str} | ⭐ {m['rating']}/5 · Trust {m['review_trust_score']:.0f}/100 · **{m.get('buy_recommendation', 'BUY_NOW')}**"
                    )
                return "\n".join(lines)

            if any(w in ml for w in ["price", "cost", "cheap", "cheaper", "store", "site", "where", "kaha"]):
                best_s = top.get("best_store") or top.get("source") or "Verified Store"
                best_p = top.get("lowest_store_price") or top.get("price")
                lines = [
                    f"**Best Price Verdict:** **{top['product_name']}** starts at **₹{best_p:,.0f}** on **{best_s}**.",
                    "",
                ]
                for idx, m in enumerate(matches[:3], 1):
                    lines.append(f"{idx}. **{m['product_name']}** — ₹{m['price']:,.0f} ({m.get('source', 'Store')}) · Verdict: **{m.get('buy_recommendation', 'BUY_NOW')}**")
                lines.append("\nUse the store buttons on any card below to check live stock on **Flipkart, Amazon.in, Meesho, Ajio, Croma & Reliance Digital**.")
                return "\n".join(lines)

            if any(w in ml for w in ["wait", "should i buy", "now", "timing"]):
                verdict = top.get("buy_recommendation", "BUY_NOW")
                reason = top.get("buy_reason") or "Good rating & pricing fit"
                return (
                    f"**Buy / Wait Verdict for {top['product_name']}:** **{verdict}** at **₹{top['price']:,.0f}**.\n"
                    f"• **Reason:** {reason}\n"
                    f"• **Rating & Trust:** ⭐ {top['rating']}/5 · Trust {top['review_trust_score']:.0f}/100"
                )

            if any(w in ml for w in ["spec", "ram", "processor", "cpu", "storage", "battery", "gaming", "coding", "ai"]):
                lines = [f"**Top Hardware Match:** **{top['product_name']}** (₹{top['price']:,.0f}):", ""]
                for idx, m in enumerate(matches[:3], 1):
                    specs = m.get("specifications") or {}
                    spec_str = ", ".join(f"{k.upper()}: {v}" for k, v in list(specs.items())[:4] if v) or "See product page for full specs"
                    lines.append(f"{idx}. **{m['product_name']}** — {spec_str} | ₹{m['price']:,.0f} (⭐ {m['rating']}/5)")
                return "\n".join(lines)

            lines = [f"**Top Recommendation:** **{top['product_name']}** at **₹{top['price']:,.0f}** ({top.get('buy_recommendation', 'BUY_NOW')}).", ""]
            for idx, m in enumerate(matches[:3], 1):
                specs = m.get("specifications") or {}
                spec_bits = [f"{k}: {v}" for k, v in list(specs.items())[:3] if v]
                spec_str = f" ({', '.join(spec_bits)})" if spec_bits else ""
                lines.append(
                    f"{idx}. **{m['product_name']}** — **₹{m['price']:,.0f}**{spec_str} | ⭐ {m['rating']}/5 · Trust {m['review_trust_score']:.0f}/100"
                )
            lines.append("\nClick any product card below for **30-day prices, reviews & store links**.")
            return "\n".join(lines)

        if any(w in ml for w in ["should i buy", "buy now", "wait", "sale", "best time"]):
            return ("**Buying Timing Tip:** Choose **BUY NOW** when a product has a 10–30% real discount, ≥4.0⭐ verified rating, and matches your budget. Tell me the product or budget (e.g. *\"laptop under 60k\"*) to check a specific item right now.")
        if any(w in ml for w in ["recommend", "suggest", "best"]):
            return ("**Quick Verdict:** Tell me your product category and budget (e.g. *\"laptop under 60k for coding\"* or *\"5G phone under 25k\"*) and I'll give you top verified picks instantly.")
        if any(w in ml for w in ["price", "cost", "how much", "cheap", "store", "site"]):
            return ("Share any product name or category and I will show verified ₹ prices + clickable links for **Flipkart, Amazon.in, Meesho, Ajio, Croma & Reliance Digital**.")
        if any(w in ml for w in ["review", "opinion", "reliable", "fake"]):
            return ("Ask about any product and I will show its **Review Trust Score (0–100)**, pros/cons, and suspicious-review flags.")
        if any(w in ml for w in ["compare", "difference", "vs", "versus"]):
            return "Name the two products or category you want compared (e.g. *\"Compare laptops under 60k\"*) and I will break them down side-by-side."
        return "Hello! I'm **IntelliShop AI**. Ask me things like *\"Best laptop under 60k\"*, *\"5G phone under 20k\"*, *\"Compare Sony vs JBL headphones\"*, or *\"Should I buy Dell Inspiron now or wait?\"*"

    # ── Internal ───────────────────────────────────────────────────────────────

    def _call_model(self, prompt: str, max_tokens: int = 400, temperature: float = 0.1, timeout_sec: float = 6.0) -> str:
        from ibm_watsonx_ai.foundation_models import ModelInference
        from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
        cache_key = (settings.IBM_WATSONX_MODEL_ID, max_tokens)
        model = self._model_cache.get(cache_key)
        if model is None:
            params = {
                GenParams.DECODING_METHOD: "greedy",
                GenParams.MAX_NEW_TOKENS: max_tokens,
                GenParams.STOP_SEQUENCES: ["<|eot_id|>", "<|end_of_text|>", "\nNote:", "(Note:", "-> Incorrect"],
            }
            model = ModelInference(
                model_id=settings.IBM_WATSONX_MODEL_ID,
                api_client=self.client,
                project_id=settings.IBM_WATSONX_PROJECT_ID,
                params=params,
            )
            self._model_cache[cache_key] = model
        pool = ThreadPoolExecutor(max_workers=1)
        fut = pool.submit(model.generate_text, prompt=prompt)
        try:
            return fut.result(timeout=timeout_sec)
        except FuturesTimeoutError as exc:
            raise TimeoutError(f"watsonx.ai timed out after {timeout_sec}s") from exc
        finally:
            pool.shutdown(wait=False, cancel_futures=True)


watsonx_service = WatsonxService()
