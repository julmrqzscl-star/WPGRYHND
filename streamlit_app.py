import base64
import csv
import io
import json
import re
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="Bitsaje · Greyhound Boost",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CUSTOM_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Archivo:ital,wght@0,500;0,700;1,800&family=JetBrains+Mono:wght@500;700&display=swap');

  .stApp {
    background-color: #030304;
    color: #F5F4F0;
    font-family: 'Archivo', system-ui, sans-serif;
  }

  .block-container {
    max-width: 1180px;
    padding-top: 1.75rem;
    padding-bottom: 3rem;
  }

  .bitsaje-brand {
    font-family: 'Archivo', sans-serif;
    font-style: italic;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #FFFFFF;
    margin: 0;
  }

  .bitsaje-kicker {
    font-family: 'Archivo', sans-serif;
    font-style: italic;
    font-weight: 800;
    font-size: 0.72rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #9498A1;
    margin-bottom: 0.25rem;
  }

  .greyhound-stage {
    position: relative;
    width: 100%;
    height: 155px;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 0.4rem 0 0.8rem 0;
  }

  .greyhound-halo {
    position: absolute;
    left: 12%;
    right: 12%;
    bottom: 10px;
    height: 54px;
    border-radius: 9999px;
    background: rgba(255, 255, 255, 0.14);
    filter: blur(26px);
    pointer-events: none;
  }

  .greyhound-sweep-wrap {
    position: relative;
    z-index: 2;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .greyhound-runner {
    height: 122px;
    width: auto;
    object-fit: contain;
    filter: drop-shadow(0 14px 24px rgba(0, 0, 0, 0.9));
  }

  .greyhound-running .greyhound-sweep-wrap {
    animation: gbSweep 1.65s linear infinite;
  }

  .greyhound-running .greyhound-runner {
    animation: gbGallop 0.38s cubic-bezier(0.38, 0.05, 0.62, 0.95) infinite;
  }

  .greyhound-horizon {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 10px;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.35), transparent);
  }

  @keyframes gbGallop {
    0%   { transform: translateY(2px) rotate(-1.5deg) scaleX(0.97) scaleY(1.02); }
    28%  { transform: translateY(-9px) rotate(-3.5deg) scaleX(1.06) scaleY(0.95); }
    56%  { transform: translateY(1px) rotate(2.4deg) scaleX(0.96) scaleY(1.03); }
    100% { transform: translateY(2px) rotate(-1.5deg) scaleX(0.97) scaleY(1.02); }
  }

  @keyframes gbSweep {
    0%   { transform: translateX(-28%); opacity: 0.25; }
    18%  { opacity: 1; }
    82%  { opacity: 1; }
    100% { transform: translateX(28%); opacity: 0.25; }
  }

  .stTextArea textarea, .stTextInput input {
    background-color: #08090C !important;
    color: #F5F4F0 !important;
    border-color: rgba(255, 255, 255, 0.18) !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.82rem !important;
  }

  .stButton > button[kind="primary"] {
    background-color: #F5F4F0 !important;
    color: #030304 !important;
    font-weight: 800 !important;
    border: none !important;
  }

  .stButton > button[kind="secondary"] {
    background-color: #111317 !important;
    color: #FFFFFF !important;
    border: 1px solid rgba(255, 255, 255, 0.2) !important;
  }

  .stTabs [data-baseweb="tab-list"] {
    gap: 1.5rem;
    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
  }

  .stTabs [data-baseweb="tab"] {
    color: #9498A1;
    font-weight: 600;
    padding-left: 0;
    padding-right: 0;
  }

  .stTabs [aria-selected="true"] {
    color: #FFFFFF !important;
  }

  hr {
    border-color: rgba(255, 255, 255, 0.12) !important;
  }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

CAMPAIGN_TEMPLATES = [
    "Hola {nombre}, tenemos disponibilidad inmediata. Responde SI para confirmar.",
    "Aviso importante para {nombre}: tu solicitud fue priorizada hoy.",
    "Recordatorio urgente: comunícate por este medio para finalizar tu gestión.",
]


def load_greyhound_base64() -> Optional[str]:
    base_dir = Path(__file__).resolve().parent
    candidates = [
        base_dir / "assets" / "greyhound_cyborg.png",
        base_dir / "webpad_streamlit" / "assets" / "greyhound_cyborg.png",
        base_dir / "public" / "assets" / "aistudio" / "image_eedc0d1a.png",
        base_dir / "android-project" / "app" / "src" / "main" / "res" / "drawable-nodpi" / "greyhound_cyborg.png",
        base_dir / "app" / "src" / "main" / "res" / "drawable-nodpi" / "greyhound_cyborg.png",
    ]
    for path in candidates:
        if path.exists():
            return base64.b64encode(path.read_bytes()).decode("ascii")
    return None


def render_greyhound_stage(is_running: bool) -> None:
    b64 = load_greyhound_base64()
    if not b64:
        return
    cls = "greyhound-running" if is_running else ""
    st.markdown(
        f"""
        <div class="greyhound-stage {cls}">
          <div class="greyhound-halo"></div>
          <div class="greyhound-sweep-wrap">
            <img class="greyhound-runner" src="data:image/png;base64,{b64}" alt="Galgo Cyborg Greyhound Boost" />
          </div>
          <div class="greyhound-horizon"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def normalize_mexico_10(raw_phone: str) -> Optional[str]:
    digits = re.sub(r"\D", "", raw_phone or "")
    if len(digits) == 10:
        return digits
    if len(digits) == 12 and digits.startswith("52"):
        return digits[2:]
    if len(digits) == 13 and digits.startswith("521"):
        return digits[3:]
    if len(digits) > 10:
        return digits[-10:]
    return None


def parse_bulk_contacts(raw_text: str) -> Tuple[List[Dict[str, str]], int, int]:
    trimmed = (raw_text or "").strip()
    if not trimmed:
        return [], 0, 0

    candidates: List[Tuple[str, str, str]] = []
    rejected = 0

    if trimmed.startswith("[") or trimmed.startswith("{"):
        try:
            payload = json.loads(trimmed)
            items = payload if isinstance(payload, list) else payload.get("contacts", [])
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict):
                        phone = str(
                            item.get("phone10")
                            or item.get("phone")
                            or item.get("telefono")
                            or item.get("celular")
                            or ""
                        )
                        name = str(item.get("name") or item.get("nombre") or "").strip()
                        role = str(
                            item.get("role") or item.get("rol") or item.get("segmento") or "Campaña"
                        ).strip()
                        if phone:
                            candidates.append((name, role or "Campaña", phone))
                        else:
                            rejected += 1
        except Exception:
            pass

    if not candidates:
        lines = trimmed.splitlines()
        for idx, raw_line in enumerate(lines):
            line = raw_line.strip()
            if not line:
                continue
            if idx == 0 and re.search(r"(nombre|name)", line, re.I) and re.search(r"(tel|cel|phone)", line, re.I):
                continue

            delimiter = ";" if ";" in line else ("\t" if "\t" in line else ",")
            cols = [c.strip().strip("\"'") for c in line.split(delimiter) if c.strip()]

            if len(cols) >= 3:
                candidates.append((cols[0], cols[1] or "Campaña", cols[2]))
            elif len(cols) == 2:
                if normalize_mexico_10(cols[0]):
                    candidates.append((cols[1] or "Contacto", "Campaña", cols[0]))
                else:
                    candidates.append((cols[0] or "Contacto", "Campaña", cols[1]))
            elif len(cols) == 1:
                candidates.append(("", "Campaña", cols[0]))

    seen = set()
    valid: List[Dict[str, str]] = []
    duplicates = 0

    for i, (name, role, phone_raw) in enumerate(candidates):
        phone10 = normalize_mexico_10(phone_raw)
        if not phone10:
            rejected += 1
            continue
        if phone10 in seen:
            duplicates += 1
            continue
        seen.add(phone10)
        valid.append(
            {
                "id": f"st-{phone10}-{i}",
                "name": (name or f"Contacto {phone10[-4:]}")[:80],
                "role": (role or "Campaña")[:60],
                "phone10": phone10,
            }
        )

    return valid, duplicates, rejected


def find_android_project_dir() -> Optional[Path]:
    base_dir = Path(__file__).resolve().parent
    candidate = base_dir / "android-project"
    if candidate.exists():
        return candidate
    if (base_dir / "app" / "build.gradle.kts").exists():
        return base_dir
    return None


def iter_android_files(project_dir: Path) -> List[Path]:
    allowed_roots = {"app", "gradle", ".github", "build.gradle.kts", "settings.gradle.kts", "gradle.properties", "README.md"}
    is_root = project_dir == Path(__file__).resolve().parent
    files: List[Path] = []
    for file_path in project_dir.rglob("*"):
        if not file_path.is_file():
            continue
        rel = file_path.relative_to(project_dir)
        if is_root and rel.parts[0] not in allowed_roots:
            continue
        files.append(file_path)
    return sorted(files, key=lambda p: str(p))


def build_android_zip_bytes() -> Optional[bytes]:
    project_dir = find_android_project_dir()
    if not project_dir:
        return None
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in iter_android_files(project_dir):
            zf.write(file_path, arcname=file_path.relative_to(project_dir))
    return buf.getvalue()


if "contacts" not in st.session_state:
    st.session_state.contacts = [
        {"id": "c1", "name": "Carlos Méndez", "role": "Cliente VIP", "phone10": "5512345678"},
        {"id": "c2", "name": "Laura Ramírez", "role": "Sucursal Norte", "phone10": "5613807315"},
        {"id": "c3", "name": "Jorge Hernández", "role": "Logística", "phone10": "3319283746"},
    ]

if "raw_input" not in st.session_state:
    st.session_state.raw_input = (
        "Carlos Méndez, Cliente VIP, 5512345678\n"
        "Laura Ramírez, Sucursal Norte, +52 56 1380 7315\n"
        "Jorge Hernández, Logística, 3319283746"
    )

if "history" not in st.session_state:
    st.session_state.history = []

if "sprint_active" not in st.session_state:
    st.session_state.sprint_active = True

if "campaign_message" not in st.session_state:
    st.session_state.campaign_message = CAMPAIGN_TEMPLATES[0]


# Top Bar (3-Zone Clean Structure)
top_l, top_r = st.columns([4, 1])
with top_l:
    st.markdown('<div class="bitsaje-kicker">Bitsaje · Greyhound Boost</div>', unsafe_allow_html=True)
    st.markdown('<h1 class="bitsaje-brand" style="font-size:2.1rem;">BITSAJE</h1>', unsafe_allow_html=True)
with top_r:
    android_zip = build_android_zip_bytes()
    if android_zip:
        st.download_button(
            "Descargar APK .zip",
            data=android_zip,
            file_name="Bitsaje-Android-Proyecto.zip",
            mime="application/zip",
            type="primary",
            use_container_width=True,
        )

tab_campana, tab_webpad, tab_codigo, tab_guia = st.tabs(
    ["Campaña", "Web Pad", "Código APK", "Guía APK"]
)

# ------------------------------------------------------------------------------
# TAB 1: CAMPAÑA & SIMULADOR DUAL SIM
# ------------------------------------------------------------------------------
with tab_campana:
    col_hero, col_dispatch = st.columns([6, 5], gap="large")

    with col_hero:
        st.markdown('<h2 class="bitsaje-brand" style="font-size:2.4rem;line-height:1.08;">Envío masivo SMS con rotación Dual SIM</h2>', unsafe_allow_html=True)
        st.caption("Carga listas desde Web Pad y alterna SIM 1 ↔ SIM 2 directamente desde Android.")

        render_greyhound_stage(st.session_state.sprint_active)
        st.session_state.sprint_active = st.toggle("Correr galgo", value=st.session_state.sprint_active, key="hero_sprint")

        st.divider()
        st.markdown("**Rotación Dual SIM & Marcado**")
        st.caption("Alternancia automática SIM 1 ↔ SIM 2 con formato nacional a 10 dígitos para Telcel, UNEFON y AT&T.")
        st.divider()
        st.markdown("**Host Local Web Pad**")
        st.caption("Sube archivos CSV/TXT en Streamlit o sincroniza directo al teléfono por Wi-Fi (:8765).")

    with col_dispatch:
        st.subheader("Campaña")
        campaign_title = st.text_input("Nombre de campaña", value="Campaña VIP Octubre")

        tpl_idx = st.selectbox(
            "Plantilla rápida",
            options=range(len(CAMPAIGN_TEMPLATES)),
            format_func=lambda i: CAMPAIGN_TEMPLATES[i][:48] + "...",
        )
        if st.button("Aplicar plantilla", type="secondary"):
            st.session_state.campaign_message = CAMPAIGN_TEMPLATES[tpl_idx]

        message_text = st.text_area(
            f"Mensaje ({len(st.session_state.campaign_message)}/160)",
            value=st.session_state.campaign_message,
            max_chars=160,
            height=105,
        )
        st.session_state.campaign_message = message_text

        st.divider()
        st.subheader("Líneas y marcado")
        sim_col, fmt_col, pause_col = st.columns(3)
        with sim_col:
            dual_sim_rot = st.toggle("Rotación Dual SIM", value=True)
        with fmt_col:
            dial_format = st.radio("Marcado", ["10 dígitos", "+52"], horizontal=True)
        with pause_col:
            cadence_sec = st.selectbox("Pausa", [1.5, 2.0, 3.0], index=0)

        single_sim = "SIM 1 · Telcel"
        if not dual_sim_rot:
            single_sim = st.radio("Línea fija", ["SIM 1 · Telcel", "SIM 2 · UNEFON"], horizontal=True)

        st.divider()
        st.subheader(f"Destinatarios ({len(st.session_state.contacts)})")
        selected_names = st.multiselect(
            "Selecciona contactos para esta campaña",
            options=[f"{c['name']} ({c['phone10']})" for c in st.session_state.contacts],
            default=[f"{c['name']} ({c['phone10']})" for c in st.session_state.contacts],
        )

        if st.button(f"INICIAR ENVÍO MASIVO ({len(selected_names)})", type="primary", use_container_width=True, disabled=not selected_names or not message_text.strip()):
            targets = [
                c for c in st.session_state.contacts
                if f"{c['name']} ({c['phone10']})" in selected_names
            ]
            progress_bar = st.progress(0)
            status_box = st.empty()
            sim_labels = ["SIM 1 · Telcel", "SIM 2 · UNEFON"]
            results = []
            for idx, target in enumerate(targets):
                used_sim = sim_labels[idx % 2] if dual_sim_rot else single_sim
                dialed = target["phone10"] if dial_format == "10 dígitos" else f"+52{target['phone10']}"
                status_box.code(f"{used_sim} → {target['name']} ({dialed})")
                time.sleep(min(cadence_sec, 0.45))
                progress_bar.progress((idx + 1) / len(targets))
                results.append(
                    {
                        "name": target["name"],
                        "phone": dialed,
                        "sim": used_sim,
                        "status": "Enviado",
                    }
                )

            st.session_state.history.insert(
                0,
                {
                    "title": campaign_title or "Campaña Masiva",
                    "at": datetime.now().strftime("%d/%m/%Y · %H:%M:%S"),
                    "strategy": "Rotación Dual SIM (SIM 1 ↔ SIM 2)" if dual_sim_rot else single_sim,
                    "message": message_text,
                    "results": results,
                },
            )
            st.success(f"Campaña enviada a {len(targets)} destinatario(s).")

        if st.session_state.history:
            st.divider()
            st.subheader("Historial reciente")
            for batch in st.session_state.history[:3]:
                st.markdown(f"**{batch['title']}** · `{batch['at']}`")
                st.caption(batch["strategy"])
                st.dataframe(pd.DataFrame(batch["results"]), use_container_width=True, hide_index=True)

# ------------------------------------------------------------------------------
# TAB 2: WEB PAD
# ------------------------------------------------------------------------------
with tab_webpad:
    st.markdown('<div class="bitsaje-kicker">Web Pad · Host Local</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bitsaje-brand" style="font-size:2rem;">Listas de contactos</h2>', unsafe_allow_html=True)

    render_greyhound_stage(st.session_state.sprint_active)

    col_up, col_db = st.columns(2, gap="large")
    with col_up:
        uploaded = st.file_uploader("Archivo .csv, .txt o .json", type=["csv", "txt", "json"], key="wp_file")
        if uploaded is not None:
            text_val = uploaded.getvalue().decode("utf-8", errors="ignore")
            if text_val != st.session_state.get("wp_last_file_text"):
                st.session_state.raw_input = text_val
                st.session_state.wp_last_file_text = text_val

        raw_val = st.text_area("Pegar lista (Nombre, Segmento, 10 dígitos)", key="raw_input", height=200)
        replace_mode = st.checkbox("Reemplazar lista actual", value=False, key="wp_replace")

        valid, dups, rej = parse_bulk_contacts(raw_val)
        st.caption(f"{len(valid)} válidos · {dups} duplicados · {rej} ignorados")

        b1, b2 = st.columns(2)
        with b1:
            if st.button(f"Subir lista ({len(valid)})", type="primary", use_container_width=True, key="wp_apply"):
                if replace_mode:
                    st.session_state.contacts = valid
                else:
                    existing = {c["phone10"] for c in st.session_state.contacts}
                    st.session_state.contacts.extend([c for c in valid if c["phone10"] not in existing])
                st.success(f"{len(st.session_state.contacts)} contactos en lista.")
        with b2:
            if st.button("Vaciar", type="secondary", use_container_width=True, key="wp_clear"):
                st.session_state.contacts = []

        st.divider()
        target_phone_url = st.text_input("Puente Wi-Fi al teléfono (:8765)", value="http://192.168.1.75:8765")
        if st.button("Enviar directo al teléfono", type="secondary", use_container_width=True):
            payload = valid if valid else st.session_state.contacts
            clean = target_phone_url.strip().rstrip("/")
            endpoint = clean if clean.endswith("/api/contacts") else f"{clean}/api/contacts"
            try:
                r = requests.post(endpoint, data=json.dumps(payload), headers={"Content-Type": "text/plain"}, timeout=5)
                r.raise_for_status()
                st.success(f"Sincronizado con Android: {r.text}")
            except Exception as exc:
                st.error(f"Sin conexión a {endpoint}: {exc}")

    with col_db:
        st.subheader(f"Lista guardada ({len(st.session_state.contacts)})")
        if st.session_state.contacts:
            df = pd.DataFrame(st.session_state.contacts)[["name", "role", "phone10"]]
            df.columns = ["Nombre", "Segmento", "Teléfono"]
            st.dataframe(df, use_container_width=True, hide_index=True, height=340)

            csv_buf = io.StringIO()
            w = csv.writer(csv_buf)
            w.writerow(["Nombre", "Segmento", "Telefono"])
            for c in st.session_state.contacts:
                w.writerow([c["name"], c["role"], c["phone10"]])

            d1, d2 = st.columns(2)
            with d1:
                st.download_button("Exportar CSV", csv_buf.getvalue().encode("utf-8"), "bitsaje-contactos.csv", "text/csv", use_container_width=True)
            with d2:
                st.download_button("Copiar / Descargar JSON", json.dumps(st.session_state.contacts, indent=2, ensure_ascii=False).encode("utf-8"), "bitsaje-contactos.json", "application/json", use_container_width=True)
        else:
            st.info("Sin contactos cargados.")

# ------------------------------------------------------------------------------
# TAB 3: CÓDIGO APK
# ------------------------------------------------------------------------------
with tab_codigo:
    st.markdown('<div class="bitsaje-kicker">Código Fuente</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bitsaje-brand" style="font-size:2rem;">Kotlin & Jetpack Compose</h2>', unsafe_allow_html=True)
    project_dir = find_android_project_dir()
    if project_dir:
        all_files = [
            p for p in iter_android_files(project_dir)
            if p.suffix in {".kt", ".yml", ".kts", ".xml", ".properties", ".md"}
        ]
        chosen = st.selectbox(
            "Archivo del proyecto Android",
            options=all_files,
            format_func=lambda p: str(p.relative_to(project_dir)),
        )
        if chosen:
            lang = "kotlin" if chosen.suffix in {".kt", ".kts"} else ("yaml" if chosen.suffix == ".yml" else "xml")
            st.code(chosen.read_text(encoding="utf-8", errors="ignore"), language=lang)
    else:
        st.info("Agrega la carpeta android-project/ junto a streamlit_app.py para explorar los archivos Kotlin.")

# ------------------------------------------------------------------------------
# TAB 4: GUÍA APK
# ------------------------------------------------------------------------------
with tab_guia:
    st.markdown('<div class="bitsaje-kicker">Compilación APK</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bitsaje-brand" style="font-size:2rem;">Genera tu APK desde GitHub Actions</h2>', unsafe_allow_html=True)

    g1, g2 = st.columns(2, gap="large")
    with g1:
        st.markdown("**01 · Descarga el proyecto Bitsaje en ZIP**")
        st.caption("Incluye `.github/workflows/build-apk.yml`, configuración Gradle y todo el código fuente Kotlin.")
        st.divider()
        st.markdown("**02 · Súbelo a GitHub**")
        st.caption("Crea o actualiza tu repositorio en github.com con las carpetas `.github/`, `app/` y `gradle/`.")
    with g2:
        st.markdown("**03 · Compila en GitHub Actions**")
        st.caption("Abre la pestaña Actions y descarga el artefacto `Bitsaje-app-debug` con `app-debug.apk`.")
        st.divider()
        st.markdown("**04 · Activa Ajustes restringidos y Dual SIM**")
        st.caption("En Android 13–15, entra a Ajustes de Bitsaje > ⋮ > Permitir ajustes restringidos y habilita SMS y Teléfono.")
