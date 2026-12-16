"""Indian ingredient normalisation + allergen/diet knowledge.

Hand-built seed dictionary, extended at import time by the generated
app/data/aliases.json (Anna-Data CC BY 4.0 + Indian Food Ingredients &
Label Variants CC BY 4.0; see MODEL_CARD.md). Hand-built entries win
on conflict. Hindi/regional name -> canonical ingredient, canonical
ingredient -> allergen tags, diet classification signals.
"""

import json as _json
import pathlib as _pathlib

# regional / variant name -> canonical ingredient
ALIASES: dict[str, str] = {
    "besan": "gram flour", "chana dal": "split chickpea", "chole": "chickpea",
    "kabuli chana": "chickpea", "rajma": "kidney bean", "masoor dal": "red lentil",
    "moong dal": "mung bean", "urad dal": "black gram", "toor dal": "pigeon pea",
    "arhar dal": "pigeon pea", "atta": "whole wheat flour", "maida": "refined wheat flour",
    "sooji": "semolina", "rava": "semolina", "poha": "flattened rice",
    "dahi": "curd", "paneer": "cottage cheese", "ghee": "clarified butter",
    "makhan": "butter", "doodh": "milk", "anda": "egg", "ande": "egg",
    "murgi": "chicken", "machli": "fish", "jhinga": "prawn",
    "moongphali": "peanut", "singdana": "peanut", "kaju": "cashew",
    "badam": "almond", "pista": "pistachio", "akhrot": "walnut",
    "til": "sesame", "sarso": "mustard", "rai": "mustard seed",
    "jeera": "cumin", "dhania": "coriander", "haldi": "turmeric",
    "adrak": "ginger", "lahsun": "garlic", "pyaz": "onion",
    "tamatar": "tomato", "aloo": "potato", "gajar": "carrot",
    "matar": "peas", "palak": "spinach", "methi": "fenugreek",
    "bhindi": "okra", "baingan": "brinjal", "karela": "bitter gourd",
    "lauki": "bottle gourd", "chawal": "rice", "basmati": "basmati rice",
    "sabudana": "tapioca", "nariyal": "coconut", "imli": "tamarind",
    "hing": "asafoetida", "elaichi": "cardamom", "dalchini": "cinnamon",
    "laung": "clove", "kesar": "saffron", "gur": "jaggery",
    "shakkar": "sugar", "namak": "salt", "mirchi": "chilli",
    "hari mirch": "green chilli", "nimbu": "lemon", "aam": "mango",
    "kela": "banana", "seb": "apple", "angoor": "grapes",
}

# canonical ingredient -> allergen tags (EU-14 + India-relevant legumes)
ALLERGENS: dict[str, list[str]] = {
    "milk": ["milk"], "curd": ["milk"], "cottage cheese": ["milk"],
    "clarified butter": ["milk"], "butter": ["milk"], "cheese": ["milk"],
    "cream": ["milk"], "yoghurt": ["milk"], "yogurt": ["milk"],
    "egg": ["egg"],
    "whole wheat flour": ["gluten", "wheat"], "refined wheat flour": ["gluten", "wheat"],
    "semolina": ["gluten", "wheat"], "wheat": ["gluten", "wheat"],
    "bread": ["gluten", "wheat"], "pasta": ["gluten", "wheat"],
    "peanut": ["peanut"],
    "cashew": ["tree_nut"], "almond": ["tree_nut"], "pistachio": ["tree_nut"],
    "walnut": ["tree_nut"], "hazelnut": ["tree_nut"],
    "sesame": ["sesame"], "mustard": ["mustard"], "mustard seed": ["mustard"],
    "soy": ["soy"], "soya": ["soy"], "tofu": ["soy"],
    "fish": ["fish"], "prawn": ["shellfish"], "shrimp": ["shellfish"],
    "crab": ["shellfish"],
    "chickpea": ["legume"], "split chickpea": ["legume"],
    "gram flour": ["legume"], "red lentil": ["legume"],
    "mung bean": ["legume"], "black gram": ["legume"],
    "pigeon pea": ["legume"], "kidney bean": ["legume"],
    "asafoetida": ["gluten"],  # commonly compounded with wheat flour
}

NON_VEG = {"chicken", "fish", "prawn", "shrimp", "crab", "mutton", "lamb",
           "beef", "pork", "meat", "keema"}
EGG = {"egg"}
DAIRY = {"milk", "curd", "cottage cheese", "clarified butter", "butter",
         "cheese", "cream", "yoghurt", "yogurt", "honey"}
# Jain diet excludes root vegetables + onion/garlic
JAIN_EXCLUDED = {"onion", "garlic", "potato", "carrot", "ginger", "radish",
                 "beetroot", "turnip", "yam"}

# known food/dish vocabulary for extraction (seed; extended by audit data)
FOODS = {
    "thali", "biryani", "pulao", "khichdi", "dal", "sabzi", "roti", "chapati",
    "paratha", "naan", "puri", "dosa", "idli", "vada", "sambar", "rasam",
    "upma", "poha", "sandwich", "burger", "pizza", "pasta", "noodles",
    "fried rice", "curry", "paneer butter masala", "chole bhature",
    "pav bhaji", "misal pav", "vada pav", "samosa", "pakora", "dhokla",
    "thepla", "khakra", "ladoo", "barfi", "gulab jamun", "jalebi", "kheer",
    "halwa", "salad", "soup", "raita", "chaas", "lassi", "juice",
    "cake", "biscuits", "bread", "bun", "muffin", "wrap", "roll",
}


def _load_generated_aliases() -> dict[str, str]:
    path = _pathlib.Path(__file__).parent / "data" / "aliases.json"
    try:
        return _json.loads(path.read_text(encoding="utf-8"))["aliases"]
    except Exception:
        return {}


# generated aliases extend coverage; hand-built ALIASES above win
ALIASES = {**_load_generated_aliases(), **ALIASES}
