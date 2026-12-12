"""Bilingual English & Urdu UI strings (ported and expanded for all 10 screens)."""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    "app_name": {"en": "Pakistani Panorama", "ur": "پاکستانی پینوراما"},
    "tagline": {
        "en": "AI Heritage Explorer & Offline Guide",
        "ur": "مصنوعی ذہانت اور آف لائن ثقافتی رہنما",
    },
    "choose_language": {"en": "Choose Your Language", "ur": "اپنی زبان منتخب کریں"},
    "choose_language_sub": {
        "en": "You can switch between English and Urdu anytime in Settings.",
        "ur": "آپ سیٹنگز میں کسی بھی وقت انگریزی اور اردو کے درمیان تبدیلی کر سکتے ہیں۔",
    },
    "continue_btn": {"en": "Continue", "ur": "آگے بڑھیں"},
    "nav_home": {"en": "Home", "ur": "ہوم"},
    "nav_explore": {"en": "Explore", "ur": "دریافت"},
    "nav_recognize": {"en": "Recognize", "ur": "شناخت"},
    "nav_guide": {"en": "Guide", "ur": "رہنما"},
    "nav_settings": {"en": "Settings", "ur": "سیٹنگز"},
    "offline_banner": {
        "en": "Offline mode — Bundled catalogue, search, audio scripts & local Q&A work without internet.",
        "ur": "آف لائن موڈ — محفوظ مقامات، تلاش، آڈیو اسکرپٹ اور مقامی سوالات بغیر انٹرنیٹ کام کر رہے ہیں۔",
    },
    "home_greeting": {"en": "Discover Pakistan's Living Heritage", "ur": "پاکستان کے زندہ تاریخی ورثے کو دریافت کریں"},
    "search_placeholder": {
        "en": "Search forts, mosques, cities, Urdu or Roman Urdu...",
        "ur": "قلعے، مساجد، شہر یا اردو میں تلاش کریں...",
    },
    "featured_sites": {"en": "Featured UNESCO & Iconic Sites", "ur": "نمایاں اور عالمی ورثہ مقامات"},
    "nearby_sites": {"en": "Near Your Reference City", "ur": "آپ کے منتخب شہر کے قریب"},
    "audio_quick_card": {"en": "Listen to Offline Audio Tours", "ur": "آف لائن آڈیو گائیڈ سنیں"},
    "open_audio_guide": {"en": "Open Audio Guide", "ur": "آڈیو گائیڈ کھولیں"},
    "places_count": {"en": "places available offline", "ur": "مقامات آف لائن دستیاب ہیں"},
    "empty_places": {
        "en": "No places match your filter. Try clearing filters or downloading packs.",
        "ur": "آپ کے فلٹر کے مطابق کوئی مقام نہیں ملا۔ فلٹر صاف کریں یا پیک ڈاؤن لوڈ کریں۔",
    },
    "recognize_title": {"en": "AI Monument Recognition", "ur": "تصویر سے تاریخی مقام کی شناخت"},
    "recognize_subtitle": {
        "en": "Capture or upload a monument photo. Powered by Gemini vision.",
        "ur": "کسی تاریخی عمارت کی تصویر لیں یا اپ لوڈ کریں۔ جیمنائی وژن سے منسلک۔",
    },
    "camera_btn": {"en": "Take Photo (Camera)", "ur": "کیمرہ سے تصویر لیں"},
    "gallery_btn": {"en": "Upload from Gallery / Files", "ur": "گیلری یا فائل سے تصویر منتخب کریں"},
    "analyze_btn": {"en": "Identify Monument", "ur": "مقام کی شناخت کریں"},
    "retake_btn": {"en": "Choose Another Photo", "ur": "دوسری تصویر منتخب کریں"},
    "analyzing": {"en": "Analyzing monument with Gemini...", "ur": "جیمنائی کے ذریعے تصویر کا تجزیہ جاری ہے..."},
    "privacy_photo": {
        "en": "Privacy: Your photo is stripped of GPS/EXIF metadata, resized, and sent to Gemini only for identification. It is not stored by Pakistani Panorama.",
        "ur": "رازداری: تصویر سے لوکیشن اور اضافی معلومات ہٹا کر صرف شناخت کے لیے بھیجی جاتی ہے اور سرور پر محفوظ نہیں کی جاتی۔",
    },
    "confidence_high": {"en": "Confidence: High", "ur": "اعتماد: زیادہ"},
    "confidence_medium": {"en": "Confidence: Medium (Possible Match)", "ur": "اعتماد: درمیانہ (ممکنہ مشابہت)"},
    "confidence_low": {"en": "Confidence: Low / Unknown", "ur": "اعتماد: کم / نامعلوم"},
    "unknown_tips": {
        "en": "Could not verify a Pakistani historical monument. Tips: photograph the full facade in clear daylight, avoid close-ups of people or crowds, or search manually.",
        "ur": "پاکستان کے کسی تاریخی مقام کی تصدیق نہیں ہو سکی۔ مشورہ: دن کی روشنی میں پوری عمارت کی واضح تصویر لیں یا دستی تلاش استعمال کریں۔",
    },
    "open_place_detail": {"en": "Open Place Details", "ur": "مقام کی تفصیل کھولیں"},
    "ask_guide_about": {"en": "Ask AI Heritage Guide", "ur": "اے آئی رہنما سے پوچھیں"},
    "search_manually": {"en": "Search Catalogue Manually", "ur": "فہرست میں دستی تلاش کریں"},
    "explore_title": {"en": "Explore Heritage Map", "ur": "تاریخی نقشہ دریافت کریں"},
    "directions_btn": {"en": "Directions in Maps", "ur": "نقشے میں راستہ دیکھیں"},
    "sync_extra_btn": {"en": "Fetch Extra Places Online", "ur": "آن لائن اضافی مقامات حاصل کریں"},
    "guide_title": {"en": "AI Heritage Guide", "ur": "اے آئی ثقافتی رہنما"},
    "guide_general_mode": {
        "en": "General Pakistan Heritage Mode",
        "ur": "عمومی پاکستانی ورثہ موڈ",
    },
    "guide_placeholder": {
        "en": "Ask about history, timings, tickets, or how to reach...",
        "ur": "تاریخ، اوقات، ٹکٹ یا پہنچنے کے راستے کے بارے میں پوچھیں...",
    },
    "send_btn": {"en": "Send", "ur": "بھیجیں"},
    "suggested_questions": {"en": "Suggested Questions (Instant Offline Q&A)", "ur": "تجویز کردہ سوالات (فوری آف لائن جوابات)"},
    "source_local": {"en": "Verified Offline Q&A", "ur": "تصدیق شدہ آف لائن جواب"},
    "source_cache": {"en": "Cached Answer", "ur": "محفوظ شدہ جواب"},
    "source_groq": {"en": "AI Guide (Groq)", "ur": "اے آئی رہنما (گروک)"},
    "audio_title": {"en": "Offline Audio Guide", "ur": "آف لائن آڈیو گائیڈ"},
    "play_btn": {"en": "Play", "ur": "چلائیں"},
    "pause_btn": {"en": "Pause", "ur": "روکیں"},
    "stop_btn": {"en": "Stop", "ur": "بند کریں"},
    "speed_label": {"en": "Speed", "ur": "رفتار"},
    "place_detail_facts": {"en": "Key Historical Facts", "ur": "اہم تاریخی حقائق"},
    "place_detail_visiting": {"en": "Visiting Information", "ur": "سیاحتی معلومات"},
    "place_detail_sources": {"en": "Verified Sources", "ur": "مستند حوالہ جات"},
    "favourite_add": {"en": "Save Favourite", "ur": "پسندیدہ میں شامل کریں"},
    "favourite_remove": {"en": "Saved in Favourites", "ur": "پسندیدہ میں محفوظ"},
    "search_title": {"en": "Search Heritage Catalogue", "ur": "تاریخی ورثے میں تلاش کریں"},
    "recent_searches": {"en": "Recent Searches", "ur": "حالیہ تلاش"},
    "settings_title": {"en": "Settings & Offline Packs", "ur": "سیٹنگز اور آف لائن پیکس"},
    "language_label": {"en": "App Language", "ur": "ایپ کی زبان"},
    "ref_city_label": {"en": "Reference City (for Nearby)", "ur": "قریبی مقامات کے لیے شہر"},
    "auto_speak_label": {"en": "Auto-speak AI Guide answers", "ur": "اے آئی رہنما کے جوابات خودکار پڑھیں"},
    "backend_url_label": {"en": "Backend Server URL", "ur": "بیک اینڈ سرور ایڈریس"},
    "packs_heading": {"en": "Downloadable Heritage Packs", "ur": "ڈاؤن لوڈ کے قابل ورثہ پیکس"},
    "download_pack": {"en": "Download", "ur": "ڈاؤن لوڈ"},
    "remove_pack": {"en": "Remove", "ur": "ہٹائیں"},
    "installed_badge": {"en": "Installed", "ur": "انسٹال شدہ"},
    "clear_cache_btn": {"en": "Clear Chat & AI Cache", "ur": "چیٹ اور کیش صاف کریں"},
    "privacy_heading": {"en": "Privacy & AI Disclosure", "ur": "رازداری اور اے آئی وضاحت"},
    "privacy_body": {
        "en": "Gemini is used strictly for image recognition. Groq is used strictly for chatbot answers when local Q&A does not match. No API keys are stored in this app. Offline catalogue and Q&A work without internet.",
        "ur": "جیمنائی صرف تصویر کی شناخت کے لیے اور گروک صرف چیٹ بوٹ کے لیے استعمال ہوتا ہے جب مقامی سوالات میں جواب نہ ملے۔ اس ایپ میں کوئی اے پی آئی کی محفوظ نہیں ہے۔",
    },
    "back_btn": {"en": "Back", "ur": "واپس"},
    "retry_btn": {"en": "Retry", "ur": "دوبارہ کوشش کریں"},
}


def t(key: str, lang: str = "en") -> str:
    entry = STRINGS.get(key)
    if not entry:
        return key
    return entry.get(lang, entry.get("en", key))
