"""Pakistani Panorama — Flet mobile app (10 screens).

Screens: splash, language, home, recognize (Gemini via backend),
explore (map list + directions handoff), guide (Groq via backend,
local Q&A first), audio (TTS), place detail, search, settings.
No API keys live in this app; all AI calls go through the FastAPI backend.
"""

from __future__ import annotations

import threading

import flet as ft

from src.api_client import BackendClientError
from src.geo import build_directions_url, sort_places_nearby
from src.i18n import t
from src.image_prep import prepare_image_bytes
from src.qa_matcher import match_local_qa
from src.search import search_places
from src.state import AppState
from src.theme import CATEGORY_LABELS, MOTIF_COLORS, PALETTE
from src.tts import split_sentences_for_speech

TABS = ["home", "explore", "recognize", "guide", "settings"]
TAB_ICONS = [ft.Icons.HOME, ft.Icons.EXPLORE, ft.Icons.CAMERA_ALT, ft.Icons.CHAT, ft.Icons.SETTINGS]


def main(page: ft.Page) -> None:
    state = AppState.create()
    lang = lambda: state.language  # noqa: E731
    page.title = "Pakistani Panorama"
    page.bgcolor = PALETTE["bg"]
    page.padding = 0
    page.theme_mode = ft.ThemeMode.LIGHT

    picker = ft.FilePicker()
    launcher = ft.UrlLauncher()
    page.overlay.extend([picker, launcher])

    ui: dict = {"busy": False, "error": "", "photo_bytes": None, "photo_name": "",
                "chat_busy": False, "audio_playing": False}

    # ---------- helpers ----------
    def txt(key, size=14, weight=None, color=None):
        return ft.Text(t(key, lang()), size=size, weight=weight, color=color or PALETTE["ink"])

    def raw(s, size=14, weight=None, color=None):
        return ft.Text(s or "", size=size, weight=weight, color=color or PALETTE["ink"])

    def place_name(p):
        return p.get("name_ur") if lang() == "ur" else p.get("name_en", "")

    def place_field(p, base):
        return p.get(f"{base}_ur") or p.get(f"{base}_en", "") if lang() == "ur" else p.get(f"{base}_en", "")

    def banner():
        if not state.is_offline:
            return ft.Container(height=0)
        return ft.Container(
            content=txt("offline_banner", 12, color=PALETTE["warning"]),
            bgcolor=PALETTE["warning_soft"], padding=10)

    def error_box():
        if not ui["error"]:
            return ft.Container(height=0)
        return ft.Container(content=raw(ui["error"], 13, color=PALETTE["error"]),
                            bgcolor=PALETTE["error_soft"], padding=10, border_radius=8)

    def place_card(p, subtitle=""):
        motif = (p.get("images") or [{}])[0].get("motif", "monument")
        c1, c2 = MOTIF_COLORS.get(motif, MOTIF_COLORS["monument"])
        fav = p["id"] in state.db.get_favourite_ids()
        return ft.Card(content=ft.Container(
            padding=12,
            content=ft.Row([
                ft.Container(width=54, height=54, border_radius=12, bgcolor=c1,
                             alignment=ft.Alignment.CENTER,
                             content=ft.Icon(ft.Icons.LOCATION_ON, color=c2, size=28)),
                ft.Column(expand=True, spacing=2, controls=[
                    raw(place_name(p), 16, ft.FontWeight.BOLD),
                    raw(subtitle or f"{place_field(p,'city')}, {p.get('province','')}", 12,
                        color=PALETTE["muted"]),
                    raw(place_field(p, "summary"), 12, color=PALETTE["muted"]),
                ]),
                ft.Icon(ft.Icons.FAVORITE if fav else ft.Icons.FAVORITE_BORDER,
                        color=PALETTE["terracotta"]),
            ]),
            on_click=lambda e, pid=p["id"]: state.navigate("detail", place_id=pid)))

    def section(title_key):
        return txt(title_key, 18, ft.FontWeight.BOLD, PALETTE["primary"])

    def empty_state(key="empty_places"):
        return ft.Container(padding=24, alignment=ft.Alignment.CENTER,
                            content=txt(key, 14, color=PALETTE["muted"]))

    def run_bg(fn):
        threading.Thread(target=fn, daemon=True).start()

    # ---------- screens ----------
    def splash():
        def go():
            import time
            time.sleep(1.2)
            state.screen = "home" if state.has_chosen_language() else "language"
            render()
            run_bg(state.sync_with_backend)
        run_bg(go)
        return ft.Container(expand=True, bgcolor=PALETTE["primary_dark"],
                            alignment=ft.Alignment.CENTER,
                            content=ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                              controls=[
                                                  ft.Icon(ft.Icons.MAP, size=72, color=PALETTE["gold"]),
                                                  raw(t("app_name", lang()), 30, ft.FontWeight.BOLD, "#FFFFFF"),
                                                  raw(t("tagline", lang()), 14, color="#D8E6DE"),
                                                  ft.ProgressRing(color=PALETTE["gold"]),
                                              ]))

    def language_screen():
        def choose(code):
            state.set_language(code)
            state.screen = "home"
            render()
        return ft.Container(expand=True, padding=24, content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=16, controls=[
                ft.Icon(ft.Icons.LANGUAGE, size=56, color=PALETTE["primary"]),
                txt("choose_language", 24, ft.FontWeight.BOLD, PALETTE["primary"]),
                txt("choose_language_sub", 13, color=PALETTE["muted"]),
                ft.FilledButton("English", width=260, on_click=lambda e: choose("en")),
                ft.FilledButton("اردو", width=260, on_click=lambda e: choose("ur")),
            ]))

    def home():
        places = state.db.get_all_places()
        featured = [p for p in places if p.get("unesco")][:8] or places[:8]
        city = state.get_reference_city()
        nearby = sort_places_nearby(places, city["latitude"], city["longitude"])[:6]
        controls = [
            banner(),
            ft.Container(padding=16, bgcolor=PALETTE["primary"], content=ft.Column(controls=[
                raw(t("app_name", lang()), 24, ft.FontWeight.BOLD, "#FFFFFF"),
                raw(t("home_greeting", lang()), 14, color="#D8E6DE"),
                raw(f"{len(places)} {t('places_count', lang())}", 12, color=PALETTE["gold"]),
            ])),
            ft.Container(padding=12, content=ft.OutlinedButton(
                t("search_placeholder", lang()), icon=ft.Icons.SEARCH,
                on_click=lambda e: state.navigate("search"))),
            ft.Container(padding=12, content=ft.Column(spacing=8, controls=[
                section("featured_sites"),
                *([place_card(p) for p in featured] or [empty_state()]),
                section("nearby_sites"),
                raw(f"{city.get('name_ur') if lang()=='ur' else city.get('name_en','')}", 12,
                    color=PALETTE["muted"]),
                *([place_card(p, f"{d:.0f} km · {place_field(p,'city')}") for d, p in nearby]
                  or [empty_state()]),
                ft.Card(content=ft.Container(padding=14, content=ft.Column(controls=[
                    txt("audio_quick_card", 16, ft.FontWeight.BOLD, PALETTE["primary"]),
                    ft.FilledButton(t("open_audio_guide", lang()), icon=ft.Icons.HEADPHONES,
                                    on_click=lambda e: state.navigate("audio")),
                ]))),
            ])),
        ]
        return ft.ListView(expand=True, controls=controls)

    def recognize():
        result = state.last_recognition_result

        def pick_photo(e):
            async def _pick():
                files = await picker.pick_files(file_type=ft.FilePickerFileType.IMAGE,
                                                with_data=True)
                if files:
                    ui["photo_bytes"] = files[0].bytes
                    ui["photo_name"] = files[0].name
                    ui["error"] = ""
                    render()
            page.run_task(_pick)

        def analyze(e):
            if not ui["photo_bytes"] or ui["busy"]:
                return
            ui["busy"] = True
            ui["error"] = ""
            render()

            def work():
                try:
                    jpeg = prepare_image_bytes(ui["photo_bytes"])
                    res = state.api.recognize(jpeg)
                    state.last_recognition_result = res
                    state.is_offline = False
                except BackendClientError as exc:
                    ui["error"] = exc.message
                    if exc.code == "offline":
                        state.is_offline = True
                except Exception as exc:  # image prep etc.
                    ui["error"] = str(exc)
                finally:
                    ui["busy"] = False
                    render()
            run_bg(work)

        controls = [banner(), ft.Container(padding=16, content=ft.Column(spacing=12, controls=[
            txt("recognize_title", 22, ft.FontWeight.BOLD, PALETTE["primary"]),
            txt("recognize_subtitle", 13, color=PALETTE["muted"]),
            ft.FilledButton(t("gallery_btn", lang()), icon=ft.Icons.PHOTO_LIBRARY,
                            on_click=pick_photo),
            raw(t("camera_btn", lang()) + " — " +
                ("Android par gallery picker se camera bhi choose kar sakte hain."
                 if lang() == "ur" else
                 "on Android the picker can also open the camera."), 12, color=PALETTE["muted"]),
            raw(ui["photo_name"], 13, color=PALETTE["primary"]) if ui["photo_name"]
            else ft.Container(height=0),
            ft.FilledButton(t("analyze_btn", lang()), icon=ft.Icons.CAMERA_ALT,
                            disabled=not ui["photo_bytes"] or ui["busy"], on_click=analyze),
            ft.ProgressRing() if ui["busy"] else ft.Container(height=0),
            txt("analyzing", 13, color=PALETTE["muted"]) if ui["busy"] else ft.Container(height=0),
            error_box(),
            txt("privacy_photo", 11, color=PALETTE["muted"]),
        ]))]
        if result:
            unknown = (result.get("name", "").lower() == "unknown"
                       or result.get("confidence") == "low")
            if unknown:
                controls.append(ft.Container(padding=16, content=ft.Column(spacing=10, controls=[
                    txt("confidence_low", 17, ft.FontWeight.BOLD, PALETTE["warning"]),
                    txt("unknown_tips", 13),
                    ft.OutlinedButton(t("search_manually", lang()), icon=ft.Icons.SEARCH,
                                      on_click=lambda e: state.navigate("search")),
                    ft.OutlinedButton(t("retake_btn", lang()), on_click=pick_photo),
                ])))
            else:
                conf_key = "confidence_high" if result.get("confidence") == "high" else "confidence_medium"
                btns = []
                if result.get("place_id"):
                    btns.append(ft.FilledButton(
                        t("open_place_detail", lang()),
                        on_click=lambda e: state.navigate("detail", place_id=result["place_id"])))
                btns.append(ft.FilledButton(
                    t("ask_guide_about", lang()), icon=ft.Icons.CHAT,
                    on_click=lambda e: state.navigate(
                        "guide", place_id=result.get("place_id"),
                        recognized_context={
                            "name": result.get("name", ""), "city": result.get("city", ""),
                            "province": result.get("province", ""),
                            "confidence": result.get("confidence", "medium"),
                            "history": result.get("history", ""),
                            "built_in": result.get("built_in", ""),
                            "famous_for": result.get("famous_for", "")})))
                controls.append(ft.Container(padding=16, content=ft.Column(spacing=8, controls=[
                    raw(result.get("name", ""), 22, ft.FontWeight.BOLD, PALETTE["primary"]),
                    raw(f"{result.get('city','')}, {result.get('province','')}", 13,
                        color=PALETTE["muted"]),
                    txt(conf_key, 13, ft.FontWeight.BOLD, PALETTE["gold"]),
                    raw(result.get("history", ""), 14),
                    raw(result.get("built_in", ""), 13) if result.get("built_in") else ft.Container(height=0),
                    raw(result.get("famous_for", ""), 13) if result.get("famous_for") else ft.Container(height=0),
                    *btns,
                ])))
        return ft.ListView(expand=True, controls=controls)

    def explore():
        places = state.db.get_all_places()
        city = state.get_reference_city()
        nearby = sort_places_nearby(places, city["latitude"], city["longitude"])

        def directions(p):
            async def _open():
                await launcher.launch_url(build_directions_url(
                    p["latitude"], p["longitude"], p.get("name_en", "")))
            page.run_task(_open)

        def fetch_extra(e):
            ui["busy"] = True
            render()

            def work():
                try:
                    extra = state.api.fetch_places()
                    state.db.save_extra_places(extra)
                    state.is_offline = False
                    ui["error"] = ""
                except BackendClientError as exc:
                    ui["error"] = exc.message
                    state.is_offline = exc.code == "offline"
                finally:
                    ui["busy"] = False
                    render()
            run_bg(work)

        rows = []
        for d, p in nearby[:40]:
            rows.append(ft.Card(content=ft.Container(padding=12, content=ft.Column(controls=[
                ft.Row([ft.Icon(ft.Icons.LOCATION_ON, color=PALETTE["primary"]),
                        ft.Column(expand=True, controls=[
                            raw(place_name(p), 15, ft.FontWeight.BOLD),
                            raw(f"{d:.0f} km · {place_field(p,'city')}, {p.get('province','')} · "
                                f"{p['latitude']:.4f}, {p['longitude']:.4f}", 12,
                                color=PALETTE["muted"])])]),
                ft.Row([
                    ft.OutlinedButton(t("open_place_detail", lang()),
                                      on_click=lambda e, pid=p["id"]: state.navigate("detail", place_id=pid)),
                    ft.OutlinedButton(t("directions_btn", lang()), icon=ft.Icons.MAP,
                                      on_click=lambda e, pp=p: directions(pp)),
                ]),
            ]))))
        return ft.ListView(expand=True, controls=[
            banner(),
            ft.Container(padding=16, content=ft.Column(spacing=8, controls=[
                txt("explore_title", 22, ft.FontWeight.BOLD, PALETTE["primary"]),
                raw(f"{len(places)} {t('places_count', lang())}", 12, color=PALETTE["muted"]),
                ft.OutlinedButton(t("sync_extra_btn", lang()), icon=ft.Icons.DOWNLOAD,
                                  disabled=ui["busy"], on_click=fetch_extra),
                ft.ProgressRing() if ui["busy"] else ft.Container(height=0),
                error_box(),
            ])),
            ft.Container(padding=12, content=ft.Column(spacing=8,
                                                       controls=rows or [empty_state()])),
        ])

    def guide():
        place = state.db.get_place(state.selected_place_id) if state.selected_place_id else None
        ctx_id = place["id"] if place else None
        messages = state.db.get_chat_messages(ctx_id)
        field = ft.TextField(hint_text=t("guide_placeholder", lang()), expand=True,
                             multiline=True, min_lines=1, max_lines=3)
        suggested = state.db.get_qa_for_place(ctx_id)[:4]

        def send(question=None):
            q = (question or field.value or "").strip()
            if not q or ui["chat_busy"]:
                return
            state.db.append_chat_message(ctx_id, "user", q)
            ui["chat_busy"] = True
            ui["error"] = ""
            render()

            def work():
                try:
                    # 1) Local predefined Q&A first — zero API usage.
                    pool = state.db.get_qa_for_place(ctx_id)
                    hit = match_local_qa(q, pool)
                    if hit:
                        qa = hit["qa"]
                        ans = qa["answer_ur"] if lang() == "ur" else qa["answer_en"]
                        state.db.append_chat_message(ctx_id, "assistant", ans, "local_qa")
                    else:
                        # 2) Groq via backend (recognized context only if verified).
                        rec = state.recognized_context
                        if rec and (rec.get("name", "").lower() == "unknown"
                                    or rec.get("confidence") == "low"):
                            rec = None
                        history = [{"role": m["role"], "text": m["text"]}
                                   for m in state.db.get_chat_messages(ctx_id)[-7:-1]]
                        resp = state.api.chat(place_id=ctx_id, recognized=rec,
                                              language=lang(), question=q, history=history)
                        state.db.append_chat_message(ctx_id, "assistant",
                                                     resp.get("answer", ""), resp.get("source", "groq"))
                        state.is_offline = False
                        if state.db.get_setting("auto_speak") == "true":
                            state.speech.speak_text(resp.get("answer", ""), language=lang())
                except BackendClientError as exc:
                    ui["error"] = exc.message
                    state.is_offline = exc.code == "offline"
                    state.db.append_chat_message(
                        ctx_id, "assistant",
                        "Offline: sirf saved Q&A jawab de sakta hoon. Suggested questions try karein."
                        if lang() == "ur" else
                        "I am offline right now — I can only answer from saved Q&A. "
                        "Try a suggested question.", "local_qa")
                finally:
                    ui["chat_busy"] = False
                    render()
            run_bg(work)

        bubbles = []
        for m in messages:
            mine = m["role"] == "user"
            src = {"local_qa": "source_local", "cache": "source_cache",
                   "groq": "source_groq"}.get(m.get("source", ""), "")
            bubbles.append(ft.Container(
                alignment=ft.Alignment.CENTER_RIGHT if mine else ft.Alignment.CENTER_LEFT,
                content=ft.Container(
                    padding=10, border_radius=12,
                    bgcolor=PALETTE["primary_soft"] if mine else PALETTE["card"],
                    content=ft.Column(spacing=2, controls=[
                        raw(m["text"], 14),
                        txt(src, 10, color=PALETTE["muted"]) if src and not mine
                        else ft.Container(height=0),
                    ]))))
        title = place_name(place) if place else (
            state.recognized_context.get("name") if state.recognized_context
            else t("guide_general_mode", lang()))
        return ft.Column(expand=True, controls=[
            banner(),
            ft.Container(padding=16, content=ft.Column(spacing=4, controls=[
                txt("guide_title", 22, ft.FontWeight.BOLD, PALETTE["primary"]),
                raw(title, 14, color=PALETTE["muted"]),
                txt("suggested_questions", 12, ft.FontWeight.BOLD),
                ft.Row(wrap=True, controls=[
                    ft.OutlinedButton(
                        (qa["question_ur"] if lang() == "ur" else qa["question_en"])[:60],
                        on_click=lambda e, qq=qa: send(
                            qq["question_ur"] if lang() == "ur" else qq["question_en"]))
                    for qa in suggested]),
                error_box(),
            ])),
            ft.ListView(expand=True, padding=12, spacing=8,
                        controls=bubbles or [empty_state("guide_placeholder")]),
            ft.ProgressRing() if ui["chat_busy"] else ft.Container(height=0),
            ft.Container(padding=12, content=ft.Row(controls=[
                field,
                ft.FilledButton(t("send_btn", lang()), icon=ft.Icons.SEND,
                                disabled=ui["chat_busy"], on_click=lambda e: send()),
            ])),
        ])

    def audio():
        places = state.db.get_all_places()
        place = state.db.get_place(state.audio_place_id) if state.audio_place_id else (
            places[0] if places else None)
        if not place:
            return empty_state()
        script = place_field(place, "audio_script") or place_field(place, "description")
        speed = float(state.db.get_setting("audio_speed", "1.0") or 1.0)

        def play(e):
            ui["audio_playing"] = True
            render()

            def work():
                spoken = False
                for sentence in split_sentences_for_speech(script):
                    if not ui["audio_playing"]:
                        break
                    spoken = state.speech.speak_text(sentence, speed=speed,
                                                     language=lang()) or spoken
                ui["audio_playing"] = False
                if not spoken:
                    ui["error"] = ("Is device par TTS available nahi — script neeche parh sakte hain."
                                   if lang() == "ur" else
                                   "Text-to-speech is not available on this device; "
                                   "the full script is shown below.")
                render()
            run_bg(work)

        def stop(e):
            ui["audio_playing"] = False
            state.speech.stop()
            render()

        return ft.ListView(expand=True, controls=[
            banner(),
            ft.Container(padding=16, content=ft.Column(spacing=10, controls=[
                txt("audio_title", 22, ft.FontWeight.BOLD, PALETTE["primary"]),
                raw(place_name(place), 20, ft.FontWeight.BOLD),
                raw(f"{place_field(place,'city')}, {place.get('province','')}", 13,
                    color=PALETTE["muted"]),
                ft.Row([
                    ft.FilledButton(t("play_btn", lang()), icon=ft.Icons.PLAY_ARROW,
                                    disabled=ui["audio_playing"], on_click=play),
                    ft.OutlinedButton(t("stop_btn", lang()), icon=ft.Icons.STOP, on_click=stop),
                ]),
                error_box(),
                raw(script, 15),
                section("featured_sites"),
                *[place_card(p) for p in places[:10]],
            ])),
        ])

    def detail():
        p = state.db.get_place(state.selected_place_id) if state.selected_place_id else None
        if not p:
            return ft.Column(expand=True, controls=[empty_state(),
                            ft.OutlinedButton(t("back_btn", lang()),
                                              on_click=lambda e: state.go_back())])
        fav = state.db.is_favourite(p["id"])
        facts = p.get("facts_ur") if lang() == "ur" else p.get("facts_en", [])

        def directions(e):
            async def _open():
                await launcher.launch_url(build_directions_url(
                    p["latitude"], p["longitude"], p.get("name_en", "")))
            page.run_task(_open)

        def info(label, value):
            return ft.Row([raw(label, 13, ft.FontWeight.BOLD, PALETTE["primary"]),
                           raw(value or "—", 13)], wrap=True)

        return ft.ListView(expand=True, controls=[
            banner(),
            ft.Container(padding=16, content=ft.Column(spacing=10, controls=[
                ft.OutlinedButton(t("back_btn", lang()), icon=ft.Icons.ARROW_BACK,
                                  on_click=lambda e: state.go_back()),
                raw(place_name(p), 26, ft.FontWeight.BOLD, PALETTE["primary"]),
                raw(f"{place_field(p,'city')}, {p.get('province','')}", 14, color=PALETTE["muted"]),
                raw(place_field(p, "description"), 15),
                info("Era", f"{place_field(p,'era')} · {p.get('built_period','')}"),
                info("Builder", place_field(p, "builder")),
                info("Architecture", place_field(p, "architecture_style")),
                info("Material", place_field(p, "material")),
                info("Famous for", place_field(p, "famous_for")),
                section("place_detail_facts"),
                *[raw(f"• {f}", 14) for f in facts],
                section("place_detail_visiting"),
                info("Timings", place_field(p, "timings")),
                info("Ticket", place_field(p, "ticket")),
                info("How to reach", place_field(p, "how_to_reach")),
                raw(place_field(p, "visiting_notes"), 12, color=PALETTE["muted"]),
                section("place_detail_sources"),
                *[raw(f"• {s.get('title','')} ({s.get('accessed','')})", 11,
                      color=PALETTE["muted"]) for s in p.get("sources", [])],
                ft.Row(wrap=True, controls=[
                    ft.FilledButton(t("ask_guide_about", lang()), icon=ft.Icons.CHAT,
                                    on_click=lambda e: state.navigate("guide", place_id=p["id"])),
                    ft.OutlinedButton(t("open_audio_guide", lang()), icon=ft.Icons.HEADPHONES,
                                    on_click=lambda e: state.navigate("audio", place_id=p["id"])),
                    ft.OutlinedButton(t("directions_btn", lang()), icon=ft.Icons.MAP,
                                      on_click=directions),
                    ft.OutlinedButton(
                        t("favourite_remove" if fav else "favourite_add", lang()),
                        icon=ft.Icons.FAVORITE if fav else ft.Icons.FAVORITE_BORDER,
                        on_click=lambda e: (state.db.toggle_favourite(p["id"]), render())),
                ]),
            ])),
        ])

    def search():
        field = ft.TextField(hint_text=t("search_placeholder", lang()),
                             value=state.search_query, expand=True)
        cats = list(CATEGORY_LABELS.keys())
        results = search_places(state.db.get_all_places(), state.search_query,
                                state.selected_category, state.selected_province)
        provinces = ["all"] + sorted({p["province"] for p in state.db.get_all_places()})

        def do_search(e=None):
            state.search_query = field.value or ""
            state.db.add_recent_search(state.search_query)
            render()

        return ft.ListView(expand=True, controls=[
            banner(),
            ft.Container(padding=16, content=ft.Column(spacing=10, controls=[
                txt("search_title", 22, ft.FontWeight.BOLD, PALETTE["primary"]),
                ft.Row([field, ft.FilledButton(t("nav_explore", lang()), icon=ft.Icons.SEARCH,
                                               on_click=do_search)]),
                ft.Row(wrap=True, controls=[
                    ft.Chip(label=raw(CATEGORY_LABELS[c][lang()], 12),
                            selected=state.selected_category == c,
                            on_click=lambda e, cc=c: (setattr(state, "selected_category", cc),
                                                      render()))
                    for c in cats]),
                ft.Dropdown(value=state.selected_province, width=280,
                            options=[ft.dropdown.Option(x) for x in provinces],
                            on_select=lambda e: (setattr(state, "selected_province",
                                                         e.control.value), render())),
                txt("recent_searches", 13, ft.FontWeight.BOLD),
                ft.Row(wrap=True, controls=[
                    ft.OutlinedButton(q, on_click=lambda e, qq=q: (
                        setattr(state, "search_query", qq), render()))
                    for q in state.db.get_recent_searches()]),
                raw(f"{len(results)}", 12, color=PALETTE["muted"]),
            ])),
            ft.Container(padding=12, content=ft.Column(
                spacing=8, controls=[place_card(p) for p in results[:60]] or [empty_state()])),
        ])

    def settings():
        url_field = ft.TextField(label=t("backend_url_label", lang()),
                                 value=state.api.base_url, expand=True)
        cities = state.db.get_reference_cities()
        packs = state.db.get_packs()

        def pack_action(pack):
            def handler(e):
                ui["busy"] = True
                render()

                def work():
                    try:
                        if pack["installed"]:
                            state.db.remove_pack(pack["id"])
                        else:
                            payload = state.api.download_pack(pack["id"])
                            state.db.install_pack_verified(payload)
                        ui["error"] = ""
                    except Exception as exc:
                        ui["error"] = getattr(exc, "message", str(exc))
                    finally:
                        ui["busy"] = False
                        render()
                run_bg(work)
            return handler

        return ft.ListView(expand=True, controls=[
            banner(),
            ft.Container(padding=16, content=ft.Column(spacing=12, controls=[
                txt("settings_title", 22, ft.FontWeight.BOLD, PALETTE["primary"]),
                txt("language_label", 15, ft.FontWeight.BOLD),
                ft.Row([
                    ft.FilledButton("English", disabled=lang() == "en",
                                    on_click=lambda e: (state.set_language("en"), render())),
                    ft.FilledButton("اردو", disabled=lang() == "ur",
                                    on_click=lambda e: (state.set_language("ur"), render())),
                ]),
                txt("ref_city_label", 15, ft.FontWeight.BOLD),
                ft.Dropdown(
                    value=state.db.get_setting("reference_city_id", "lahore"), width=300,
                    options=[ft.dropdown.Option(c["id"], c["name_en"]) for c in cities],
                    on_select=lambda e: (state.db.set_setting("reference_city_id",
                                                              e.control.value), render())),
                ft.Switch(label=t("auto_speak_label", lang()),
                          value=state.db.get_setting("auto_speak") == "true",
                          on_change=lambda e: state.db.set_setting(
                              "auto_speak", "true" if e.control.value else "false")),
                ft.Row([url_field, ft.FilledButton(
                    "Save", on_click=lambda e: (state.set_backend_url(url_field.value or ""),
                                                run_bg(state.sync_with_backend), render()))]),
                ft.OutlinedButton(t("retry_btn", lang()),
                                  on_click=lambda e: run_bg(state.sync_with_backend)),
                ft.ProgressRing() if ui["busy"] or state.is_syncing else ft.Container(height=0),
                error_box(),
                section("packs_heading"),
                *[ft.Card(content=ft.Container(padding=12, content=ft.Row(controls=[
                    ft.Column(expand=True, controls=[
                        raw(pk["title_ur"] if lang() == "ur" else pk["title_en"], 15,
                            ft.FontWeight.BOLD),
                        raw(f"{len(pk['place_ids'])} places · "
                            f"{t('installed_badge', lang()) if pk['installed'] else ''}",
                            12, color=PALETTE["muted"])]),
                    ft.OutlinedButton(
                        t("remove_pack" if pk["installed"] else "download_pack", lang()),
                        on_click=pack_action(pk)),
                ]))) for pk in packs],
                ft.OutlinedButton(t("clear_cache_btn", lang()), icon=ft.Icons.DELETE,
                                  on_click=lambda e: (state.db.clear_chat_and_cache(), render())),
                section("privacy_heading"),
                txt("privacy_body", 13, color=PALETTE["muted"]),
            ])),
        ])

    SCREENS = {"splash": splash, "language": language_screen, "home": home,
               "recognize": recognize, "explore": explore, "guide": guide,
               "audio": audio, "detail": detail, "search": search, "settings": settings}

    def render():
        page.rtl = lang() == "ur"
        screen = state.screen if state.screen in SCREENS else "home"
        body = SCREENS[screen]()
        show_nav = screen not in {"splash", "language"}
        page.controls.clear()
        page.add(ft.Column(expand=True, spacing=0, controls=[body]))
        page.navigation_bar = ft.NavigationBar(
            selected_index=TABS.index(screen) if screen in TABS else 0,
            destinations=[ft.NavigationBarDestination(icon=ic, label=t(f"nav_{tab}", lang()))
                          for tab, ic in zip(TABS, TAB_ICONS)],
            on_change=lambda e: state.switch_tab(TABS[e.control.selected_index]),
        ) if show_nav else None
        page.update()

    state.set_render_callback(render)
    render()


if __name__ == "__main__":
    ft.run(main)
