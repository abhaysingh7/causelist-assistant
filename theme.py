"""
theme.py — the look of the app, in the style of Apple's own apps (macOS / iOS).

  * San Francisco, the Mac's system font (falls back to Inter on Windows/Android)
  * soft system greys, generous rounded corners, hairline separators, no heavy borders
  * a segmented control for the two modes, grouped sidebar sections like Settings
  * light and dark palettes taken from Apple's system colours

Streamlit doesn't let a running app switch its built-in theme, so both palettes are
applied as CSS, with !important where Streamlit's own styles would otherwise win.
"""

LIGHT = {
    "bg": "#FFFFFF",          # main window
    "side": "#F5F5F7",        # sidebar
    "group": "#FFFFFF",       # grouped sections
    "fill": "#F2F2F7",        # fields, tiles, user bubbles
    "fill2": "#E8E8ED",       # hover
    "seg": "#E9E9EE",         # segmented control track
    "seg_on": "#FFFFFF",      # selected segment
    "ink": "#1D1D1F",
    "ink2": "#6E6E73",
    "sep": "#D2D2D7",
    "accent": "#A8242E",      # deep legal red, used sparingly
    "accent_ink": "#FFFFFF",
    "link": "#A8242E",
    "shadow": "0 1px 2px rgba(0,0,0,.06), 0 4px 14px rgba(0,0,0,.05)",
    "seg_shadow": "0 1px 3px rgba(0,0,0,.12), 0 1px 1px rgba(0,0,0,.04)",
}
DARK = {
    "bg": "#161618",
    "side": "#1C1C1E",
    "group": "#2C2C2E",
    "fill": "#2C2C2E",
    "fill2": "#3A3A3C",
    "seg": "#2C2C2E",
    "seg_on": "#636366",
    "ink": "#F5F5F7",
    "ink2": "#98989D",
    "sep": "#38383A",
    "accent": "#E5484D",
    "accent_ink": "#FFFFFF",
    "link": "#FF8A8E",
    "shadow": "0 1px 2px rgba(0,0,0,.4)",
    "seg_shadow": "0 1px 3px rgba(0,0,0,.45)",
}

FONT = ('-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Helvetica Neue", '
        'Inter, "Segoe UI", Roboto, sans-serif')


def css(dark: bool) -> str:
    c = DARK if dark else LIGHT
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root {{ color-scheme: {"dark" if dark else "light"}; }}

/* ===== base ===== */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: {c["bg"]} !important; }}
.stApp *:not([data-testid="stIconMaterial"]):not(code):not(pre) {{ font-family: {FONT}; }}
.stApp, .stApp p, .stApp li, .stApp label, .stApp td, .stApp th, .stApp h1, .stApp h2, .stApp h3,
.stApp h4, .stApp .stMarkdown, .stApp span:not([data-testid="stIconMaterial"]) {{ color: {c["ink"]}; }}
.stApp p, .stApp li {{ line-height: 1.55; }}
.stApp a {{ color: {c["link"]} !important; text-decoration: none; }}
.stApp a:hover {{ text-decoration: underline; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {{ color: {c["ink2"]} !important; font-size: .82rem; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
[data-testid="stAppDeployButton"], [data-testid="stDecoration"] {{ display: none !important; }}
[data-testid="stBottom"], [data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {{ background: {c["bg"]} !important; }}
.block-container {{ max-width: 860px; padding-top: 2.5rem; }}
hr {{ border-color: {c["sep"]}; }}

/* ===== header ===== */
.nd-hero {{ text-align: center; margin: .5rem 0 1.4rem; }}
.nd-icon {{
  width: 58px; height: 58px; margin: 0 auto .9rem; border-radius: 14px;
  display: grid; place-items: center; font-size: 30px; color: #fff;
  background: linear-gradient(160deg, {c["accent"]} 0%, #6E121A 100%);
  box-shadow: 0 6px 18px rgba(168,36,46,.28);
}}
.stApp .nd-title {{
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", Inter, sans-serif !important;
  font-size: 2.6rem !important; font-weight: 700 !important; letter-spacing: -0.025em; line-height: 1.05 !important; margin: 0 !important;
}}
.stApp .nd-sub {{ color: {c["ink2"]} !important; font-size: 1.08rem !important; margin: .4rem 0 0 !important; }}
.nd-chips {{ display: flex; justify-content: center; gap: .5rem; margin-top: .9rem; flex-wrap: wrap; }}
.nd-chip {{
  display: inline-flex; align-items: center; gap: .4rem; font-size: .78rem; font-weight: 500;
  padding: .28rem .7rem; border-radius: 999px; background: {c["fill"]}; color: {c["ink2"]} !important;
}}
.nd-dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}
.nd-dot.on {{ background: #34C759; }}
.nd-dot.off {{ background: {c["ink2"]}; opacity: .55; }}

/* ===== segmented control (mode switch) ===== */
.stApp .st-key-mode_switch {{
  width: 100%; max-width: 380px; margin: 0 auto 1.6rem; padding: 3px;
  background: {c["seg"]}; border-radius: 10px;
}}
.stApp .st-key-mode_switch [data-testid="stHorizontalBlock"] {{ gap: 3px !important; flex-wrap: nowrap !important; }}
.stApp .st-key-mode_switch [data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; width: auto !important; }}
.stApp .st-key-mode_switch button {{
  min-height: 32px !important; height: 32px; padding: 0 .8rem !important;
  border: none !important; border-radius: 8px !important; box-shadow: none !important;
  background: transparent !important; justify-content: center !important;
}}
.stApp .st-key-mode_switch button p {{ font-size: .9rem; font-weight: 500; color: {c["ink2"]} !important; }}
.stApp .st-key-mode_switch button[kind="primary"], .stApp .st-key-mode_switch [data-testid="stBaseButton-primary"] {{
  background: {c["seg_on"]} !important; box-shadow: {c["seg_shadow"]} !important;
}}
.stApp .st-key-mode_switch button[kind="primary"] p, .stApp .st-key-mode_switch [data-testid="stBaseButton-primary"] p {{
  color: {c["ink"]} !important; font-weight: 600;
}}
.stApp .st-key-mode_switch button:hover p {{ color: {c["ink"]} !important; }}

/* ===== intro + example prompts ===== */
.stApp .nd-intro {{ text-align: center; color: {c["ink2"]} !important; max-width: 36rem; margin: 0 auto 1.2rem; font-size: .98rem; }}
.stApp .st-key-examples button {{
  min-height: 64px; padding: .8rem 1rem !important; text-align: left; justify-content: flex-start !important;
  background: {c["fill"]} !important; border: none !important; border-radius: 14px !important; box-shadow: none !important;
}}
.stApp .st-key-examples button p {{ color: {c["ink"]} !important; font-size: .92rem; text-align: left; white-space: normal; }}
.stApp .st-key-examples button:hover {{ background: {c["fill2"]} !important; }}

/* ===== buttons (general) ===== */
.stApp button[data-testid^="stBaseButton"] {{ border-radius: 10px !important; font-weight: 500; }}
.stApp [data-testid="stBaseButton-secondary"] {{
  background: {c["fill"]} !important; border: none !important; color: {c["ink"]} !important;
}}
.stApp [data-testid="stBaseButton-secondary"]:hover {{ background: {c["fill2"]} !important; }}
.stApp [data-testid="stBaseButton-primary"] {{ background: {c["accent"]} !important; border: none !important; }}
.stApp [data-testid="stBaseButton-primary"] p {{ color: {c["accent_ink"]} !important; }}
.stApp button:disabled {{ opacity: .45; }}
.stApp button:focus-visible {{ outline: 3px solid {c["accent"]}55 !important; outline-offset: 2px; }}

/* ===== sidebar, grouped like Settings ===== */
[data-testid="stSidebar"] {{ background: {c["side"]} !important; border-right: 1px solid {c["sep"]} !important; }}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{ padding-top: .8rem; }}
.stApp .nd-group-label {{
  font-size: 1.02rem !important; font-weight: 700 !important; letter-spacing: -0.01em;
  color: {c["ink"]} !important; margin: 1.4rem 0 .5rem .2rem !important;
}}

/* brand: Streamlit's logo slot in the sidebar's top row */
[data-testid="stSidebarHeader"] {{ align-items: center !important; padding-top: 1rem !important; padding-bottom: .5rem !important; }}
[data-testid="stSidebarHeader"] img, [data-testid="stLogo"] {{ height: 34px !important; max-width: 190px !important; }}
[data-testid="stSidebarCollapseButton"] button {{ border-radius: 8px !important; }}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{ padding-top: .4rem !important; }}
/* (old in-sidebar brand block, no longer used) */
.nd-brand {{ display: flex; align-items: center; gap: .6rem; padding: .1rem .2rem .9rem; margin-bottom: .2rem;
  border-bottom: 1px solid {c["sep"]}; }}
.nd-brand-icon {{
  width: 32px; height: 32px; border-radius: 8px; display: grid; place-items: center;
  font-size: 17px; color: #fff; flex: none;
  background: linear-gradient(160deg, {c["accent"]} 0%, #6E121A 100%);
  box-shadow: 0 3px 10px rgba(168,36,46,.25);
}}
.stApp .nd-brand-name {{ font-size: 1.12rem !important; font-weight: 700 !important; letter-spacing: -0.02em; color: {c["ink"]} !important; }}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {{
  background: {c["group"]} !important; border: none !important; border-radius: 12px !important;
  box-shadow: {c["shadow"]};
}}
[data-testid="stSidebar"] label p {{ font-size: .86rem; color: {c["ink"]} !important; }}
.nd-spacer {{ height: .6rem; }}
.nd-list {{ margin: 0; padding-left: 1.1rem; }}
.nd-list li {{ font-size: .88rem; padding: .15rem 0; }}
.nd-lists {{ width: 100%; border-collapse: collapse; font-size: .84rem; }}
.nd-lists td {{ padding: .4rem .1rem; border-bottom: 1px solid {c["sep"]}; color: {c["ink"]} !important; }}
.nd-lists tr:last-child td {{ border-bottom: none; }}
.nd-lists td.n {{ text-align: right; color: {c["ink2"]} !important; font-variant-numeric: tabular-nums; }}

/* ===== fields: select, date, text, file drop ===== */
.stApp [data-baseweb="select"] > div, .stApp [data-baseweb="input"], .stApp [data-baseweb="input"] > div,
.stApp [data-baseweb="base-input"], .stApp [data-baseweb="textarea"], .stApp input, .stApp textarea {{
  background-color: {c["fill"]} !important; color: {c["ink"]} !important;
  border-color: transparent !important; border-radius: 10px !important;
}}
.stApp [data-baseweb="select"] svg, .stApp [data-baseweb="input"] svg {{ fill: {c["ink2"]} !important; color: {c["ink2"]} !important; }}
.stApp input::placeholder, .stApp textarea::placeholder {{ color: {c["ink2"]} !important; opacity: 1; }}
[data-testid="stFileUploaderDropzone"] {{
  background: {c["fill"]} !important; border: 1px dashed {c["sep"]} !important; border-radius: 12px !important;
}}
[data-testid="stFileUploaderDropzone"] * {{ color: {c["ink2"]} !important; }}
[data-testid="stFileUploaderDropzone"] button {{ background: {c["group"]} !important; }}

/* Date and select boxes have several inner layers with their own white backgrounds:
   clear all of them, then paint only the outer box. */
.stApp [data-testid="stDateInput"] *, .stApp [data-testid="stSelectbox"] [data-baseweb="select"] *,
.stApp [data-testid="stTextInput"] * {{
  background-color: transparent !important; border-color: transparent !important; box-shadow: none !important;
}}
.stApp [data-testid="stDateInput"] [data-baseweb="input"], .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div,
.stApp [data-testid="stTextInput"] [data-baseweb="input"] {{
  background-color: {c["fill"]} !important; border: none !important; border-radius: 10px !important;
}}
.stApp [data-testid="stDateInput"] input, .stApp [data-testid="stSelectbox"] [data-baseweb="select"] div,
.stApp [data-testid="stTextInput"] input {{
  color: {c["ink"]} !important; -webkit-text-fill-color: {c["ink"]} !important; caret-color: {c["accent"]};
}}

/* menus and the date picker open in a layer outside the app, so style them globally */
[data-baseweb="popover"] > div, [data-baseweb="popover"] ul, [data-baseweb="menu"], [role="listbox"] {{
  background: {c["group"]} !important; border-radius: 12px !important; box-shadow: {c["shadow"]} !important;
}}
[role="option"], [data-baseweb="popover"] li {{ background: transparent !important; color: {c["ink"]} !important; }}
[role="option"]:hover, [role="option"][aria-selected="true"] {{ background: {c["fill"]} !important; }}
[data-baseweb="calendar"], [data-baseweb="calendar"] > div, [data-baseweb="calendar"] [role="grid"],
[data-baseweb="calendar"] [role="row"], [data-baseweb="calendar"] [role="gridcell"] {{
  background: {c["group"]} !important; color: {c["ink"]} !important;
}}
[data-baseweb="calendar"] button, [data-baseweb="calendar"] div {{ color: {c["ink"]} !important; }}
[data-baseweb="calendar"] [aria-selected="true"] div {{ background: {c["accent"]} !important; color: #fff !important; }}

/* ===== chat ===== */
[data-testid="stChatMessage"] {{ background: transparent !important; padding: .4rem 0 !important; gap: .75rem; }}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
  flex-direction: row-reverse; margin-left: 15%;
}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {{
  background: {c["fill"]}; border-radius: 18px; padding: .6rem 1rem; flex: 0 1 auto;
}}
[data-testid="stChatMessageAvatarAssistant"], [data-testid="stChatMessageAvatarCustom"] {{
  background: linear-gradient(160deg, {c["accent"]} 0%, #6E121A 100%) !important; border-radius: 9px !important;
}}
[data-testid="stChatInput"], [data-testid="stChatInput"] > div {{
  background: {c["fill"]} !important; border: none !important; border-radius: 22px !important; box-shadow: none !important;
}}
[data-testid="stChatInput"] textarea {{ background: transparent !important; color: {c["ink"]} !important; }}
[data-testid="stChatInputSubmitButton"] {{ background: {c["accent"]} !important; border-radius: 50% !important; }}
[data-testid="stChatInputSubmitButton"] svg {{ fill: #fff !important; color: #fff !important; }}
.stApp .stMarkdown table {{ border-collapse: collapse; font-size: .9rem; width: 100%; }}
.stApp .stMarkdown th {{ background: {c["fill"]}; font-weight: 600; text-align: left; }}
.stApp .stMarkdown th, .stApp .stMarkdown td {{ border-bottom: 1px solid {c["sep"]}; padding: .45rem .6rem; }}
.nd-file {{ font-size: .82rem; color: {c["ink2"]} !important; }}

/* ===== expanders, status, alerts ===== */
[data-testid="stExpander"] details {{ background: {c["fill"]} !important; border: none !important; border-radius: 12px !important; }}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {{ color: {c["ink"]} !important; }}
[data-testid="stAlertContainer"] {{ background: {c["fill"]} !important; border-radius: 12px !important; border: none !important; }}
[data-testid="stAlertContainer"] * {{ color: {c["ink"]} !important; }}
.nd-sources a {{ display: block; padding: .3rem 0; font-size: .9rem; border-bottom: 1px solid {c["sep"]}; }}
.nd-sources a:last-child {{ border-bottom: none; }}

/* ===== appearance switch, top-right ===== */
.stApp .st-key-appearance {{
  position: fixed !important; top: .75rem; right: 4.2rem; z-index: 1000001; width: auto !important;
  padding: .25rem .75rem .25rem .55rem; border-radius: 999px; background: {c["fill"]};
}}
.stApp .st-key-appearance [data-testid="stCheckbox"], .stApp .st-key-appearance label {{ margin: 0 !important; }}
.stApp .st-key-appearance label p {{ font-size: .82rem !important; color: {c["ink2"]} !important; }}

/* ===== Legal assistant: greeting and chat-history sidebar ===== */
.stApp .nd-greeting {{
  text-align: center; font-size: 1.9rem !important; font-weight: 600 !important; letter-spacing: -0.02em;
  color: {c["ink"]} !important; margin: 3.5rem 0 1rem !important;
}}
.nd-history {{ margin-top: .2rem; }}
.nd-hist-item {{
  font-size: .88rem; padding: .5rem .7rem; border-radius: 8px; color: {c["ink"]};
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
.nd-hist-item.active {{ background: {c["fill2"]}; font-weight: 500; }}
.stApp .nd-hist-note {{ font-size: .8rem !important; color: {c["ink2"]} !important; margin: .4rem .7rem !important; }}
.stApp .st-key-new_chat button {{ justify-content: flex-start !important; background: {c["group"]} !important; box-shadow: {c["shadow"]}; }}

/* ===== motion, in the Apple manner: few, smooth, quick ===== */
:root {{ --ease: cubic-bezier(.32,.72,0,1); --ease-out: cubic-bezier(.22,1,.36,1); }}
@keyframes nd-rise {{ from {{ opacity: 0; transform: translateY(10px) scale(.985); }} to {{ opacity: 1; transform: none; }} }}
@keyframes nd-fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
@keyframes nd-pop  {{ from {{ opacity: .6; transform: scale(.96); }} to {{ opacity: 1; transform: none; }} }}

/* switching light/dark eases the colours instead of snapping */
.stApp, [data-testid="stSidebar"], [data-testid="stBottom"] > div, .nd-chip, .nd-hist-item,
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stChatInput"], [data-baseweb="select"] > div,
[data-baseweb="input"], .stApp .stMarkdown, .stApp p, .stApp label {{
  transition: background-color .4s var(--ease), color .4s var(--ease), box-shadow .4s var(--ease);
}}
/* the one entrance: the header settles in when the app opens */
.nd-icon {{ animation: nd-rise .7s var(--ease-out) both; }}
.stApp .nd-title {{ animation: nd-rise .7s var(--ease-out) .06s both; }}
.stApp .nd-sub, .nd-chips {{ animation: nd-rise .7s var(--ease-out) .12s both; }}
.stApp .st-key-mode_switch {{ animation: nd-fade .6s var(--ease-out) .2s both; }}
.stApp .nd-greeting, .stApp .nd-intro {{ animation: nd-rise .6s var(--ease-out) both; }}
.stApp .st-key-examples {{ animation: nd-fade .6s var(--ease-out) .1s both; }}

/* the selected segment slides into place */
.stApp .st-key-mode_switch [data-testid="stBaseButton-primary"] {{ animation: nd-pop .32s var(--ease) both; }}
.stApp .st-key-mode_switch button {{ transition: background-color .25s var(--ease), box-shadow .25s var(--ease); }}

/* buttons respond to the press, like iOS */
.stApp button[data-testid^="stBaseButton"] {{ transition: transform .18s var(--ease), background-color .2s var(--ease), opacity .2s; }}
.stApp button[data-testid^="stBaseButton"]:active {{ transform: scale(.97); }}
.stApp .st-key-examples button {{ transition: transform .25s var(--ease), background-color .25s var(--ease); }}
.stApp .st-key-examples button:hover {{ transform: translateY(-1px); }}

/* new messages and sidebar sections ease in */
[data-testid="stChatMessage"] {{ animation: nd-rise .45s var(--ease-out) both; }}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"], .nd-history {{ animation: nd-fade .4s var(--ease-out) both; }}
[data-testid="stExpander"] details {{ transition: background-color .3s var(--ease); }}

/* people who turn off motion in their system settings get none */
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
}}

/* ===== footer ===== */
.nd-footer {{ text-align: center; margin: .5rem auto 0; max-width: 46rem; padding-bottom: 1.9rem; }}
.stApp .nd-footer p {{ font-size: .7rem !important; line-height: 1.45 !important; color: {c["ink2"]} !important; margin: 0 !important; }}
.stApp .nd-footer strong {{ color: {c["ink"]} !important; font-weight: 600; }}
.stApp .nd-footer .fine {{ font-size: .64rem !important; opacity: .8; }}
[data-testid="stBottomBlockContainer"] {{ padding-bottom: 1.2rem !important; }}
/* Keep the chat bar and footer locked to the bottom edge: stop the Mac's elastic
   "bounce" scrolling from dragging them up and down. */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{ overscroll-behavior: none !important; }}
/* Keep the chat bar and footer still: switch off the Mac's elastic "bounce" scrolling,
   which drags the bottom bar up and down at the end of a scroll, and pin the bar. */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"],
[data-testid="stMainBlockContainer"], section.main {{ overscroll-behavior: none !important; }}
[data-testid="stBottom"] {{ position: sticky !important; bottom: 0 !important; z-index: 99; transform: none !important; }}
[data-testid="stBottom"] *, .nd-footer, .nd-footer * {{ animation: none !important; }}

@media (max-width: 640px) {{
  .stApp .nd-title {{ font-size: 2rem !important; }}
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{ margin-left: 5%; }}
}}
</style>
"""