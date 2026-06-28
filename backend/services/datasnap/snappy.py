"""Snappy — local natural-language command interpreter for review mappings.

Snappy turns plain text ("pon mi email en usuario", "salta el teléfono",
"rellena todo") into structured edits to the scanned field mappings, and can
signal that the form should be filled.

PRIVACY: Snappy runs ENTIRELY locally — pure Python, no LLM, no network call.
Record values (PII) are matched and moved around in-process only; they are
never sent to any model. This is a hard requirement of DataSnap: tenant data
must never reach an LLM. Keeping interpretation local also means Snappy works
with no API key configured and responds instantly.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

from pydantic import BaseModel, Field

from backend.services.datasnap.field_mapper import FieldMapping
from backend.services.datasnap.field_parser import DataProfile


# ── Result shapes returned to the API / frontend ─────────────────────

class SnappyAction(BaseModel):
    selector: str
    op: str                 # "set_value" | "skip" | "include"
    value: str = ""
    field_label: str = ""


class SnappyResult(BaseModel):
    reply: str
    actions: list[SnappyAction] = Field(default_factory=list)
    fill: bool = False      # True → frontend should trigger the fill flow


# ── Text helpers ─────────────────────────────────────────────────────

def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text or "")
                   if unicodedata.category(c) != "Mn")


def _norm(text: str) -> str:
    text = _strip_accents(text).lower()
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    text = re.sub(r"[^a-z0-9@.\- ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Words that carry no field meaning and should be dropped before matching.
_FILLER = {
    "the", "a", "an", "field", "input", "box", "my", "your", "to", "in", "on",
    "where", "goes", "that", "says", "value",
    "el", "la", "los", "las", "un", "una", "de", "del", "campo", "casilla",
    "mi", "tu", "para", "en", "con", "donde", "va", "vaya", "dice", "diga",
    "aparece", "esta", "este", "ese", "esa", "que", "al", "lo", "le", "valor",
}

# Spanish (and shorthand) → English so Spanish commands match English labels.
_SYN = {
    "telefono": "phone", "tel": "phone", "celular": "phone", "movil": "phone",
    "correo": "email", "mail": "email", "usuario": "username", "user": "username",
    "contrasena": "password", "clave": "password", "pass": "password",
    "nombre": "name", "apellido": "last name", "direccion": "address",
    "domicilio": "address", "calle": "street address", "ciudad": "city",
    "estado": "state", "provincia": "state", "codigo": "zip", "postal": "zip",
    "fecha": "date", "nacimiento": "birth", "empresa": "company",
    "compania": "company", "trabajo": "company",
}

_ALL_WORDS = {"todo", "todos", "todas", "all", "everything", "completo", "completos"}
_FILL_VERBS = {
    "fill", "rellena", "rellenar", "rellenalo", "llena", "llenar", "completa",
    "completar", "submit", "envia", "enviar", "manda", "mandar", "dale", "hazlo", "go",
}


def _tokset(phrase: str) -> set[str]:
    return {t for t in _norm(phrase).split() if t and t not in _FILLER}


def _expand(tokens: set[str]) -> set[str]:
    out: set[str] = set()
    for t in tokens:
        out.add(t)
        if t in _SYN:
            out.update(_SYN[t].split())
    return out


def _field_tokens(m: FieldMapping) -> set[str]:
    return _tokset(" ".join(filter(None, [m.field_label, m.profile_label, m.section_label])))


def _match_fields(phrase: str, mappings: list[FieldMapping], threshold: float = 0.5) -> list[FieldMapping]:
    """All mappings tied for the best match against `phrase` (may be several)."""
    q = _expand(_tokset(phrase))
    if not q:
        return []
    scored = [(m, len(q & _field_tokens(m)) / len(q)) for m in mappings]
    best = max((s for _, s in scored), default=0.0)
    if best < threshold:
        return []
    return [m for m, s in scored if s >= best - 1e-9]


def _match_record(phrase: str, profile: Optional[DataProfile]):
    if not profile:
        return None
    q = _expand(_tokset(phrase))
    if not q:
        return None
    best, best_score = None, 0.0
    for v in profile.fields:
        ftoks = _tokset(" ".join([v.key.replace("_", " "), v.label, " ".join(v.aliases), v.category]))
        score = len(q & ftoks) / len(q) if ftoks else 0.0
        if score > best_score:
            best, best_score = v, score
    return best if best_score >= 0.5 else None


def _clean_value(value: str) -> str:
    value = (value or "").strip().strip("\"'“”").strip()
    value = re.sub(r"\s+(por favor|please|gracias|thanks|thank you)\.?$", "", value, flags=re.I)
    return value.strip()


def _names(items: list[FieldMapping]) -> str:
    labels: list[str] = []
    for m in items:
        if m.field_label not in labels:
            labels.append(m.field_label)
    if len(labels) == 1:
        return f"“{labels[0]}”"
    if len(labels) == 2:
        return f"“{labels[0]}” y “{labels[1]}”"
    return "“" + "”, “".join(labels[:-1]) + f"” y “{labels[-1]}”"


def _help_text() -> str:
    return ("No entendí eso 🤔. Prueba con: “pon mi email en usuario”, "
            "“cambia ciudad a Austin”, “salta el teléfono”, “incluye apellido” "
            "o “rellena todo”.")


# ── Command patterns ─────────────────────────────────────────────────

USE_RE = re.compile(r"\b(?:mi|my)\s+(.+?)\s+(?:for|para|en|in|into)\s+(.+)$", re.I)
SET_RE = re.compile(
    r"\b(?:set|fill|put|change|update|write|enter|pon|poner|pone|coloca|cambia|"
    r"cambiar|escribe|escribir|mete|meter|llena|llenar|rellena|rellenar)\b(.*?)"
    r"\b(?:to|with|as|=|:|a|en|con|por)\b(.+)$", re.I)
ASSIGN_RE = re.compile(r"^\s*(.+?)\s*[:=]\s*(.+)$")
# Inverted Spanish phrasing: "(en donde va) <campo> pon <valor>"
INVSET_RE = re.compile(
    r"^(.*?)\b(?:pon|pones|pone|poner|ponle|escribe|escribir|coloca|colocar|"
    r"mete|meter|asigna|asignar|set|put|write|enter)\b\s+(.+)$", re.I)
SKIP_RE = re.compile(
    r"\b(?:skip|remove|exclude|ignore|drop|omit|omite|omitir|quita|quitar|saca|"
    r"sacar|salta|saltar|deselect|uncheck|no\s+(?:rellenes|llenes|pongas|fill))\b\s+(.+)$", re.I)
INCLUDE_RE = re.compile(
    r"\b(?:include|add|enable|check|select|incluye|incluir|agrega|agregar|anade|"
    r"activa|activar|marca|marcar|tambien)\b\s+(.+)$", re.I)
CLEAR_RE = re.compile(
    r"\b(?:clear|empty|erase|reset|borra|borrar|vacia|vaciar|limpia|limpiar)\b\s+(.+)$", re.I)


# ── Result builders ──────────────────────────────────────────────────

def _set_value(targets: list[FieldMapping], value: str, source: Optional[str] = None,
               cleared: bool = False) -> SnappyResult:
    actions = [SnappyAction(selector=m.selector, op="set_value", value=value,
                            field_label=m.field_label) for m in targets]
    if cleared:
        reply = f"Vacié {_names(targets)}."
    elif source:
        reply = f"Puse tu {source} ({value}) en {_names(targets)}. ✅"
    else:
        reply = f"Puse “{value}” en {_names(targets)}. ✅"
    return SnappyResult(reply=reply, actions=actions)


def _toggle(phrase: str, mappings: list[FieldMapping], op: str) -> SnappyResult:
    n = _norm(phrase)
    if any(k in n for k in ("unmatched", "sin coincidencia", "no coinciden", "no match")):
        sel = [m for m in mappings if not m.profile_key]
    elif _tokset(phrase) & _ALL_WORDS:
        sel = list(mappings) if op == "skip" else [m for m in mappings if m.profile_key and m.value]
    else:
        sel = _match_fields(phrase, mappings)
    if not sel:
        return SnappyResult(reply=f"No encontré “{phrase.strip()}”. ¿Cómo se llama el campo en el formulario?")
    actions = [SnappyAction(selector=m.selector, op=op, value=m.value, field_label=m.field_label) for m in sel]
    verb = "Salté" if op == "skip" else "Incluí"
    return SnappyResult(reply=f"{verb} {_names(sel)}.", actions=actions)


# ── Entry point ──────────────────────────────────────────────────────

def interpret(text: str, mappings: list[FieldMapping],
              profile: Optional[DataProfile] = None) -> SnappyResult:
    """Interpret a natural-language command against the current scan mappings."""
    text = (text or "").strip()
    if not text:
        return SnappyResult(reply="Escríbeme algo, por ejemplo: “pon mi email en usuario”.")
    if not mappings:
        return SnappyResult(reply="Primero escanea un formulario (Open → Scan) y luego dime qué rellenar.")

    words = set(_norm(text).split())

    # 1) "usa mi <record> para <campo>"  → fill a field from the record
    m = USE_RE.search(text)
    if m:
        rec = _match_record(m.group(1), profile)
        targets = _match_fields(m.group(2), mappings)
        if rec and targets:
            return _set_value(targets, rec.value, source=rec.label)

    # 2) "pon <campo> a/con/en <valor>"  → set an explicit value
    m = SET_RE.search(text)
    if m:
        targets = _match_fields(m.group(1), mappings)
        value = _clean_value(m.group(2))
        if targets and value:
            return _set_value(targets, value)
        # reversed phrasing: "pon <valor> en <campo>"
        swapped = _match_fields(m.group(2), mappings)
        if swapped and m.group(1).strip():
            return _set_value(swapped, _clean_value(m.group(1)))

    # 2b) "campo = valor" / "campo: valor"
    m = ASSIGN_RE.match(text)
    if m and not words & _FILL_VERBS:
        targets = _match_fields(m.group(1), mappings)
        value = _clean_value(m.group(2))
        if targets and value:
            return _set_value(targets, value)

    # 2c) inverted Spanish: "(en donde va) <campo> pon <valor>"
    m = INVSET_RE.match(text)
    if m and not USE_RE.search(text):
        targets = _match_fields(m.group(1), mappings)
        value = _clean_value(m.group(2))
        if targets and value:
            return _set_value(targets, value)

    # 3) skip / 4) include / 5) clear
    m = SKIP_RE.search(text)
    if m:
        return _toggle(m.group(1), mappings, op="skip")
    m = INCLUDE_RE.search(text)
    if m:
        return _toggle(m.group(1), mappings, op="include")
    m = CLEAR_RE.search(text)
    if m:
        targets = _match_fields(m.group(1), mappings)
        if targets:
            return _set_value(targets, "", cleared=True)

    # 6) fill the form (optionally only certain fields)
    if words & _FILL_VERBS:
        content = words - _FILL_VERBS - _ALL_WORDS - _FILLER
        if content:
            targets = _match_fields(" ".join(content), mappings)
            if targets:
                actions = [SnappyAction(selector=m.selector, op="include", value=m.value,
                                        field_label=m.field_label) for m in targets]
                return SnappyResult(reply=f"Incluí {_names(targets)} y relleno el formulario. 🚀",
                                    actions=actions, fill=True)
        fillable = [m for m in mappings if m.profile_key and m.value]
        actions = [SnappyAction(selector=m.selector, op="include", value=m.value,
                                field_label=m.field_label) for m in fillable]
        return SnappyResult(reply=f"Rellenando {len(fillable)} campos. 🚀", actions=actions, fill=True)

    return SnappyResult(reply=_help_text())
