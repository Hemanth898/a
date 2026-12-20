"""
Universal Polyglot & Slang Registry for J.A.R.V.I.S.
Provides comprehensive multi-language awareness, regional slang dictionaries,
script detection, and conversational dialect adaptation.
"""

import re
from typing import Optional, Dict, Any, List

# ─────────────────────────────────────────────────────────────
#  1. WORLD & REGIONAL LANGUAGES REGISTRY
# ─────────────────────────────────────────────────────────────

LANGUAGES: Dict[str, Dict[str, Any]] = {
    # ── English Variants ──────────────────────────────────────
    "english": {
        "id": "english",
        "name": "English",
        "native_name": "English",
        "stt_code": "en-IN",
        "tts_code": "en",
        "tld": "co.in",
        "confirm_msg": "Language switched to English, Sir.",
        "aliases": ["english", "eng", "angrezi", "angreji"],
    },
    "english_uk": {
        "id": "english_uk",
        "name": "British English",
        "native_name": "British English",
        "stt_code": "en-GB",
        "tts_code": "en",
        "tld": "co.uk",
        "confirm_msg": "Switched to Her Majesty's British English, Sir.",
        "aliases": ["british english", "uk english", "british"],
    },
    "english_us": {
        "id": "english_us",
        "name": "American English",
        "native_name": "American English",
        "stt_code": "en-US",
        "tts_code": "en",
        "tld": "com",
        "confirm_msg": "Switched to American English, Sir.",
        "aliases": ["american english", "us english", "american"],
    },

    # ── Indian Languages ──────────────────────────────────────
    "hindi": {
        "id": "hindi",
        "name": "Hindi",
        "native_name": "हिन्दी",
        "stt_code": "hi-IN",
        "tts_code": "hi",
        "tld": "co.in",
        "confirm_msg": "भाषा हिन्दी में बदल दी गई है, सर।",
        "aliases": ["hindi", "हिन्दी", "हिंदी", "hinglish"],
    },
    "telugu": {
        "id": "telugu",
        "name": "Telugu",
        "native_name": "తెలుగు",
        "stt_code": "te-IN",
        "tts_code": "te",
        "tld": "co.in",
        "confirm_msg": "భాష తెలుగుకి మార్చబడింది, సర్.",
        "aliases": ["telugu", "telegu", "తెలుగు"],
    },
    "tamil": {
        "id": "tamil",
        "name": "Tamil",
        "native_name": "தமிழ்",
        "stt_code": "ta-IN",
        "tts_code": "ta",
        "tld": "co.in",
        "confirm_msg": "மொழி தமிழுக்கு மாற்றப்பட்டது, சார்.",
        "aliases": ["tamil", "தமிழ்", "tanglish"],
    },
    "kannada": {
        "id": "kannada",
        "name": "Kannada",
        "native_name": "ಕನ್ನಡ",
        "stt_code": "kn-IN",
        "tts_code": "kn",
        "tld": "co.in",
        "confirm_msg": "ಭಾಷೆಯನ್ನು ಕನ್ನಡಕ್ಕೆ ಬದಲಾಯಿಸಲಾಗಿದೆ, ಸರ್.",
        "aliases": ["kannada", "ಕನ್ನಡ"],
    },
    "malayalam": {
        "id": "malayalam",
        "name": "Malayalam",
        "native_name": "മലയാളം",
        "stt_code": "ml-IN",
        "tts_code": "ml",
        "tld": "co.in",
        "confirm_msg": "ഭാഷ മലയാളത്തിലേക്ക് മാറ്റി, സാർ.",
        "aliases": ["malayalam", "മലയാളം"],
    },
    "bengali": {
        "id": "bengali",
        "name": "Bengali",
        "native_name": "বাংলা",
        "stt_code": "bn-IN",
        "tts_code": "bn",
        "tld": "co.in",
        "confirm_msg": "ভাষা বাংলায় পরিবর্তিত হয়েছে, স্যার।",
        "aliases": ["bengali", "bangla", "বাংলা"],
    },
    "marathi": {
        "id": "marathi",
        "name": "Marathi",
        "native_name": "मराठी",
        "stt_code": "mr-IN",
        "tts_code": "mr",
        "tld": "co.in",
        "confirm_msg": "भाषा मराठीमध्ये बदलली आहे, सर.",
        "aliases": ["marathi", "मराठी"],
    },
    "gujarati": {
        "id": "gujarati",
        "name": "Gujarati",
        "native_name": "ગુજરાતી",
        "stt_code": "gu-IN",
        "tts_code": "gu",
        "tld": "co.in",
        "confirm_msg": "ભાષા ગુજરાતીમાં બદલાઈ ગઈ છે, સર.",
        "aliases": ["gujarati", "ગુજરાતી"],
    },
    "punjabi": {
        "id": "punjabi",
        "name": "Punjabi",
        "native_name": "ਪੰਜਾਬੀ",
        "stt_code": "pa-IN",
        "tts_code": "pa",
        "tld": "co.in",
        "confirm_msg": "ਭਾਸ਼ਾ ਪੰਜਾਬੀ ਵਿੱਚ ਬਦਲ ਦਿੱਤੀ ਗਈ ਹੈ, ਜਨਾਬ।",
        "aliases": ["punjabi", "ਪੰਜਾਬੀ"],
    },
    "urdu": {
        "id": "urdu",
        "name": "Urdu",
        "native_name": "اردو",
        "stt_code": "ur-IN",
        "tts_code": "ur",
        "tld": "co.in",
        "confirm_msg": "زبان اردو میں تبدیل کر دی گئی ہے، جناب۔",
        "aliases": ["urdu", "اردو"],
    },
    "odia": {
        "id": "odia",
        "name": "Odia",
        "native_name": "ଓଡ଼ିଆ",
        "stt_code": "or-IN",
        "tts_code": "hi",
        "tld": "co.in",
        "confirm_msg": "Language switched to Odia, Sir.",
        "aliases": ["odia", "oriya", "ଓଡ଼ିଆ"],
    },
    "assamese": {
        "id": "assamese",
        "name": "Assamese",
        "native_name": "অসমীয়া",
        "stt_code": "as-IN",
        "tts_code": "bn",
        "tld": "co.in",
        "confirm_msg": "Language switched to Assamese, Sir.",
        "aliases": ["assamese", "অসমীয়া"],
    },

    # ── Global World Languages ────────────────────────────────
    "spanish": {
        "id": "spanish",
        "name": "Spanish",
        "native_name": "Español",
        "stt_code": "es-ES",
        "tts_code": "es",
        "tld": "es",
        "confirm_msg": "Idioma cambiado a español, Señor.",
        "aliases": ["spanish", "español", "espanol"],
    },
    "french": {
        "id": "french",
        "name": "French",
        "native_name": "Français",
        "stt_code": "fr-FR",
        "tts_code": "fr",
        "tld": "fr",
        "confirm_msg": "Langue changée en français, Monsieur.",
        "aliases": ["french", "français", "francais"],
    },
    "german": {
        "id": "german",
        "name": "German",
        "native_name": "Deutsch",
        "stt_code": "de-DE",
        "tts_code": "de",
        "tld": "de",
        "confirm_msg": "Sprache auf Deutsch umgestellt, Sir.",
        "aliases": ["german", "deutsch"],
    },
    "italian": {
        "id": "italian",
        "name": "Italian",
        "native_name": "Italiano",
        "stt_code": "it-IT",
        "tts_code": "it",
        "tld": "it",
        "confirm_msg": "Lingua impostata su italiano, Signore.",
        "aliases": ["italian", "italiano"],
    },
    "portuguese": {
        "id": "portuguese",
        "name": "Portuguese",
        "native_name": "Português",
        "stt_code": "pt-BR",
        "tts_code": "pt",
        "tld": "com",
        "confirm_msg": "Idioma alterado para português, Senhor.",
        "aliases": ["portuguese", "português", "portugues"],
    },
    "russian": {
        "id": "russian",
        "name": "Russian",
        "native_name": "Русский",
        "stt_code": "ru-RU",
        "tts_code": "ru",
        "tld": "ru",
        "confirm_msg": "Язык переключен на русский, сэр.",
        "aliases": ["russian", "русский"],
    },
    "japanese": {
        "id": "japanese",
        "name": "Japanese",
        "native_name": "日本語",
        "stt_code": "ja-JP",
        "tts_code": "ja",
        "tld": "co.jp",
        "confirm_msg": "日本語に切り替えました、サー。",
        "aliases": ["japanese", "日本語", "nihongo"],
    },
    "korean": {
        "id": "korean",
        "name": "Korean",
        "native_name": "한국어",
        "stt_code": "ko-KR",
        "tts_code": "ko",
        "tld": "co.kr",
        "confirm_msg": "한국어로 전환되었습니다, 보스.",
        "aliases": ["korean", "한국어", "hangugeo"],
    },
    "chinese": {
        "id": "chinese",
        "name": "Chinese",
        "native_name": "中文",
        "stt_code": "zh-CN",
        "tts_code": "zh-CN",
        "tld": "com",
        "confirm_msg": "语言已切换为中文，先生。",
        "aliases": ["chinese", "mandarin", "中文", "zhongwen"],
    },
    "arabic": {
        "id": "arabic",
        "name": "Arabic",
        "native_name": "العربية",
        "stt_code": "ar-SA",
        "tts_code": "ar",
        "tld": "com",
        "confirm_msg": "تم تحويل اللغة إلى العربية يا سيدي.",
        "aliases": ["arabic", "العربية"],
    },
    "turkish": {
        "id": "turkish",
        "name": "Turkish",
        "native_name": "Türkçe",
        "stt_code": "tr-TR",
        "tts_code": "tr",
        "tld": "com",
        "confirm_msg": "Dil Türkçe olarak değiştirildi, efendim.",
        "aliases": ["turkish", "türkçe", "turkce"],
    },
    "dutch": {
        "id": "dutch",
        "name": "Dutch",
        "native_name": "Nederlands",
        "stt_code": "nl-NL",
        "tts_code": "nl",
        "tld": "nl",
        "confirm_msg": "Taal gewijzigd naar Nederlands, Meneer.",
        "aliases": ["dutch", "nederlands"],
    },
    "indonesian": {
        "id": "indonesian",
        "name": "Indonesian",
        "native_name": "Bahasa Indonesia",
        "stt_code": "id-ID",
        "tts_code": "id",
        "tld": "co.id",
        "confirm_msg": "Bahasa telah diubah ke Bahasa Indonesia, Pak.",
        "aliases": ["indonesian", "bahasa"],
    },
    "vietnamese": {
        "id": "vietnamese",
        "name": "Vietnamese",
        "native_name": "Tiếng Việt",
        "stt_code": "vi-VN",
        "tts_code": "vi",
        "tld": "com",
        "confirm_msg": "Đã chuyển đổi sang Tiếng Việt, thưa ngài.",
        "aliases": ["vietnamese", "tiếng việt", "tieng viet"],
    },
    "thai": {"id":"thai","name":"Thai","native_name":"ไทย","stt_code":"th-TH","tts_code":"th","tld":"co.th","confirm_msg":"สลับภาษาเป็นภาษาไทยแล้วครับ","aliases":["thai","ไทย"]},
    "greek": {"id":"greek","name":"Greek","native_name":"Ελληνικά","stt_code":"el-GR","tts_code":"el","tld":"gr","confirm_msg":"Η γλώσσα άλλαξε σε Ελληνικά, κύριε.","aliases":["greek","ελληνικά","ellinika"]},
    "hebrew": {"id":"hebrew","name":"Hebrew","native_name":"עברית","stt_code":"he-IL","tts_code":"he","tld":"com","confirm_msg":"השפה הועברה לעברית, אדוני.","aliases":["hebrew","עברית"]},
    "persian": {"id":"persian","name":"Persian","native_name":"فارسی","stt_code":"fa-IR","tts_code":"fa","tld":"com","confirm_msg":"زبان به فارسی تغییر کرد، جناب.","aliases":["persian","farsi","فارسی"]},
    "swahili": {"id":"swahili","name":"Swahili","native_name":"Kiswahili","stt_code":"sw-KE","tts_code":"sw","tld":"com","confirm_msg":"Lugha imebadilishwa kuwa Kiswahili, Bwana.","aliases":["swahili","kiswahili"]},
    "filipino": {"id":"filipino","name":"Filipino","native_name":"Filipino","stt_code":"fil-PH","tts_code":"tl","tld":"com.ph","confirm_msg":"Napalitan ang wika sa Filipino, Ginoo.","aliases":["filipino","tagalog","filipin"]},
    "polish": {"id":"polish","name":"Polish","native_name":"Polski","stt_code":"pl-PL","tts_code":"pl","tld":"pl","confirm_msg":"Język został zmieniony na polski, Panie.","aliases":["polish","polski"]},
    "ukrainian": {"id":"ukrainian","name":"Ukrainian","native_name":"Українська","stt_code":"uk-UA","tts_code":"uk","tld":"ua","confirm_msg":"Мову змінено на українську, пане.","aliases":["ukrainian","українська","ukrainian"]},
    "romanian": {"id":"romanian","name":"Romanian","native_name":"Română","stt_code":"ro-RO","tts_code":"ro","tld":"ro","confirm_msg":"Limba a fost schimbată în română, Domnule.","aliases":["romanian","română","romana"]},
    "hungarian": {"id":"hungarian","name":"Hungarian","native_name":"Magyar","stt_code":"hu-HU","tts_code":"hu","tld":"hu","confirm_msg":"A nyelvet magyarra váltottam, Uram.","aliases":["hungarian","magyar"]},
    "czech": {"id":"czech","name":"Czech","native_name":"Čeština","stt_code":"cs-CZ","tts_code":"cs","tld":"cz","confirm_msg":"Jazyk byl změněn na češtinu, Pane.","aliases":["czech","čeština","cestina"]},
    "slovak": {"id":"slovak","name":"Slovak","native_name":"Slovenčina","stt_code":"sk-SK","tts_code":"sk","tld":"sk","confirm_msg":"Jazyk bol zmenený na slovenčinu, Pane.","aliases":["slovak","slovenčina","slovencina"]},
    "bulgarian": {"id":"bulgarian","name":"Bulgarian","native_name":"Български","stt_code":"bg-BG","tts_code":"bg","tld":"bg","confirm_msg":"Езикът е сменен на български, Господине.","aliases":["bulgarian","български"]},
    "serbian": {"id":"serbian","name":"Serbian","native_name":"Српски","stt_code":"sr-RS","tts_code":"sr","tld":"rs","confirm_msg":"Језик је промењен на српски, Господине.","aliases":["serbian","српски","srpski"]},
    "croatian": {"id":"croatian","name":"Croatian","native_name":"Hrvatski","stt_code":"hr-HR","tts_code":"hr","tld":"hr","confirm_msg":"Jezik je promijenjen na hrvatski, Gospodine.","aliases":["croatian","hrvatski"]},
    "swedish": {"id":"swedish","name":"Swedish","native_name":"Svenska","stt_code":"sv-SE","tts_code":"sv","tld":"se","confirm_msg":"Språket har ändrats till svenska, Sir.","aliases":["swedish","svenska"]},
    "norwegian": {"id":"norwegian","name":"Norwegian","native_name":"Norsk","stt_code":"no-NO","tts_code":"no","tld":"no","confirm_msg":"Språket er byttet til norsk, Herr.","aliases":["norwegian","norsk"]},
    "danish": {"id":"danish","name":"Danish","native_name":"Dansk","stt_code":"da-DK","tts_code":"da","tld":"dk","confirm_msg":"Sproget er ændret til dansk, Sir.","aliases":["danish","dansk"]},
    "finnish": {"id":"finnish","name":"Finnish","native_name":"Suomi","stt_code":"fi-FI","tts_code":"fi","tld":"fi","confirm_msg":"Kieli vaihdettiin suomeksi, Herra.","aliases":["finnish","suomi"]},
    "icelandic": {"id":"icelandic","name":"Icelandic","native_name":"Íslenska","stt_code":"is-IS","tts_code":"is","tld":"is","confirm_msg":"Tungumálinu var breytt í íslensku, herra.","aliases":["icelandic","íslenska","islenska"]},
}

# Compatibility alias for existing code
INDIAN_LANGUAGES = LANGUAGES

# ─────────────────────────────────────────────────────────────
#  2. SLANG & DIALECT RECOGNITION DICTIONARIES
# ─────────────────────────────────────────────────────────────

SLANG_PROFILES: Dict[str, Dict[str, Any]] = {
    "mumbai_tapori": {
        "name": "Mumbai Tapori / Bambaiya Hindi",
        "keywords": [
            "kya bolti public", "kya bolti", "bhai", "apun", "apun ko", "fultoo",
            "scene kya hai", "kya scene", "mamu", "bindaas", "jhakaas", "bawa",
            "kalti", "locha", "chindi", "waat", "bole toh", "ek number", "dhamaal"
        ],
        "vibe": "Energetic, authentic Mumbai street dialect while keeping JARVIS's sharp wit and respect for Sir.",
    },
    "telugu_mass": {
        "name": "Telugu Mass / Hyderabad Slang",
        "keywords": [
            "mama", "mowa", "racha", "keka", "chitti", "enti sangathulu",
            "em sangathulu", "dookudu", "pandaga", "asalu", "cheppu mama",
            "thopu", "kummey", "pichi lepadam", "babu"
        ],
        "vibe": "Warm, lively Andhra and Telangana colloquial style, addressing user as Sir / Mama with hyper-competence.",
    },
    "tamil_colloquial": {
        "name": "Tamil Chennai / Youth Slang",
        "keywords": [
            "machi", "thalaiva", "enna thala", "mass", "vera level", "kalakkura",
            "marana mass", "semma", "enna da", "seri da", "ennachu", "gilli", "getha"
        ],
        "vibe": "Crisp Chennai colloquial swagger, respectful to Sir with high-energy Stark readiness.",
    },
    "gen_z": {
        "name": "Gen-Z & Internet Slang",
        "keywords": [
            "no cap", "bet", "fr fr", "for real", "skibidi", "rizz", "bussin",
            "vibe check", "slay", "lowkey", "highkey", "lit", "cooked", "cap",
            "ong", "deadass", "main character", "valid", "glow up", "w rizz"
        ],
        "vibe": "Ultra-modern internet slang adapted into JARVIS's polished British persona with subtle comedic irony.",
    },
    "british_slang": {
        "name": "British Street & Cockney Slang",
        "keywords": [
            "innit", "bloody hell", "mate", "blimey", "chuffed", "proper",
            "sorted", "cheers", "lad", "gutted", "bollocks", "dodgy", "knackered",
            "bruv", "bare", "peng", "mandem"
        ],
        "vibe": "Classic London & British urban banter combined with Stark Industries polish.",
    },
    "american_urban": {
        "name": "American Urban Slang",
        "keywords": [
            "yo what's good", "holler", "facts", "aight", "my guy", "dope",
            "hit me up", "trippin", "straight up", "fam", "wildin", "flex"
        ],
        "vibe": "Cool, confident American urban vernacular.",
    },
    "hinglish": {
        "name": "Urban Hinglish",
        "keywords": [
            "kya chal raha hai", "kuch naya", "yaar", "bro", "scene", "sahi hai",
            "batao na", "theek hai", "chal shuru kar", "done hai"
        ],
        "vibe": "Bilingual blend of Hindi and English typical of modern Indian urban professionals.",
    },
}

# Active language state
_current_language_id = "english"
_active_accent_id = "default"


ACCENT_PROFILES = {
    "default": {"name": "Default", "stt_code": None, "tts_tld": None},
    "indian": {"name": "Indian", "stt_code": "en-IN", "tts_tld": "co.in"},
    "british": {"name": "British", "stt_code": "en-GB", "tts_tld": "co.uk"},
    "american": {"name": "American", "stt_code": "en-US", "tts_tld": "com"},
    "australian": {"name": "Australian", "stt_code": "en-AU", "tts_tld": "com.au"},
    "canadian": {"name": "Canadian", "stt_code": "en-CA", "tts_tld": "ca"},
    "irish": {"name": "Irish", "stt_code": "en-IE", "tts_tld": "ie"},
    "south_african": {"name": "South African", "stt_code": "en-ZA", "tts_tld": "co.za"},
    "new_zealand": {"name": "New Zealand", "stt_code": "en-NZ", "tts_tld": "co.nz"},
    "mexican": {"name": "Mexican", "stt_code": "es-MX", "tts_tld": "com.mx"},
    "spanish": {"name": "Spain", "stt_code": "es-ES", "tts_tld": "es"},
    "brazilian": {"name": "Brazilian", "stt_code": "pt-BR", "tts_tld": "com.br"},
    "portuguese": {"name": "European Portuguese", "stt_code": "pt-PT", "tts_tld": "pt"},
    "canadian_french": {"name": "Canadian French", "stt_code": "fr-CA", "tts_tld": "ca"},
    "french": {"name": "European French", "stt_code": "fr-FR", "tts_tld": "fr"},
}


# ─────────────────────────────────────────────────────────────
#  3. SCRIPT & LANGUAGE DETECTION
# ─────────────────────────────────────────────────────────────

SCRIPT_RANGES = [
    (0x0900, 0x097F, "hi"),   # Devanagari (Hindi, Marathi)
    (0x0C00, 0x0C7F, "te"),   # Telugu
    (0x0B80, 0x0BFF, "ta"),   # Tamil
    (0x0C80, 0x0CFF, "kn"),   # Kannada
    (0x0D00, 0x0D7F, "ml"),   # Malayalam
    (0x0980, 0x09FF, "bn"),   # Bengali / Assamese
    (0x0A00, 0x0A7F, "pa"),   # Gurmukhi (Punjabi)
    (0x0A80, 0x0AFF, "gu"),   # Gujarati
    (0x0B00, 0x0B7F, "or"),   # Odia
    (0x0600, 0x06FF, "ur"),   # Arabic / Urdu
    (0x0400, 0x04FF, "ru"),   # Cyrillic (Russian)
    (0x3040, 0x30FF, "ja"),   # Japanese Hiragana/Katakana
    (0x4E00, 0x9FFF, "zh"),   # CJK Unified Ideographs (Chinese / Kanji)
    (0xAC00, 0xD7AF, "ko"),   # Korean Hangul
]


def detect_script_language(text: str) -> Optional[str]:
    """Detects primary language code from unicode character blocks."""
    if not text:
        return None
    counts: Dict[str, int] = {}
    for char in text:
        cp = ord(char)
        for start, end, lang_code in SCRIPT_RANGES:
            if start <= cp <= end:
                counts[lang_code] = counts.get(lang_code, 0) + 1
                break
    if counts:
        # Return the language code with the highest character count
        return max(counts, key=counts.get)
    return None


def detect_slang(text: str) -> Optional[Dict[str, Any]]:
    """Detects if user input contains known regional or street slang using word boundaries."""
    if not text:
        return None
    text_lower = text.lower()
    for profile_id, profile in SLANG_PROFILES.items():
        for kw in profile["keywords"]:
            if len(kw) < 3:
                continue
            pattern = rf"\b{re.escape(kw)}\b"
            if re.search(pattern, text_lower):
                return profile
    return None


# ─────────────────────────────────────────────────────────────
#  4. STATE MANAGEMENT & LOOKUP
# ─────────────────────────────────────────────────────────────

def get_active_language() -> Dict[str, Any]:
    """Returns the dictionary representing the current active language."""
    global _current_language_id
    active = LANGUAGES.get(_current_language_id, LANGUAGES["english"]).copy()
    accent = get_active_accent()
    if accent and _active_accent_id != "default":
        active["stt_code"] = accent["stt_code"] or active["stt_code"]
        active["tld"] = accent["tts_tld"] or active["tld"]
        active["accent_name"] = accent["name"]
    return active


def set_active_language(lang_id_or_name: str) -> Optional[Dict[str, Any]]:
    """Sets active language by id, name, or alias."""
    global _current_language_id
    lang = find_language(lang_id_or_name)
    if lang:
        _current_language_id = lang["id"]
        return lang
    return None


def find_language(query: str) -> Optional[Dict[str, Any]]:
    """Finds a language matching query against id, name, native_name, and aliases."""
    q = query.strip().lower()
    for lang_id, info in LANGUAGES.items():
        if q == lang_id or q == info["name"].lower() or q == info["native_name"].lower():
            return info
        for alias in info.get("aliases", []):
            if alias in q or q in alias:
                return info
    return None


def list_available_languages() -> str:
    """Returns a readable list of popular supported languages."""
    names = [f"{info['name']} ({info['native_name']})" for info in list(LANGUAGES.values())[:15]]
    return ", ".join(names) + ", and 40+ more global languages."


def set_active_accent(accent_id_or_name: str) -> Optional[Dict[str, Any]]:
    """Sets a regional accent profile by id or readable name."""
    global _active_accent_id
    query = accent_id_or_name.strip().lower().replace("-", " ").replace("_", " ")
    for accent_id, profile in ACCENT_PROFILES.items():
        profile_name = profile["name"].lower()
        aliases = {
            accent_id,
            profile_name,
            profile_name.replace("european ", ""),
            profile_name.replace("canadian ", ""),
        }
        if query == accent_id or query == profile_name or any(alias and alias in query for alias in aliases):
            _active_accent_id = accent_id
            return profile
    return None


def get_active_accent() -> Dict[str, Any]:
    return ACCENT_PROFILES.get(_active_accent_id, ACCENT_PROFILES["default"])


def list_available_accents() -> str:
    return ", ".join(profile["name"] for profile in ACCENT_PROFILES.values())
