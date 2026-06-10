from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlparse

from backend.services.datasnap.field_mapper import PageField

logger = logging.getLogger(__name__)


FIELD_SCAN_JS = """
() => {
  const cssEscape = window.CSS && CSS.escape
    ? CSS.escape
    : (value) => String(value).replace(/[^a-zA-Z0-9_-]/g, "\\\\$&");

  const attrEscape = (value) => String(value).replace(/"/g, '\\"');
  let counter = 0;

  const allElementsDeep = (root) => {
    const found = [];
    const visit = (node) => {
      if (!node || !node.querySelectorAll) return;
      node.querySelectorAll("*").forEach((el) => {
        found.push(el);
        if (el.shadowRoot) visit(el.shadowRoot);
      });
    };
    visit(root);
    return found;
  };

  const formFieldsDeep = () => allElementsDeep(document)
    .filter(el => el.matches("input, select, textarea, [contenteditable='true']"));

  const uniqueSelector = (el) => {
    if (!el.dataset.datasnapId) {
      el.dataset.datasnapId = `datasnap-${Date.now()}-${counter++}`;
    }
    return `[data-datasnap-id="${el.dataset.datasnapId}"]`;

    if (el.id) return `#${cssEscape(el.id)}`;
    if (el.name) {
      const byName = `${el.tagName.toLowerCase()}[name="${attrEscape(el.name)}"]`;
      if (document.querySelectorAll(byName).length === 1) return byName;
    }
    const parts = [];
    let node = el;
    while (node && node.nodeType === Node.ELEMENT_NODE && node !== document.body) {
      let part = node.tagName.toLowerCase();
      const parent = node.parentElement;
      if (!parent) break;
      const siblings = Array.from(parent.children).filter(child => child.tagName === node.tagName);
      if (siblings.length > 1) part += `:nth-of-type(${siblings.indexOf(node) + 1})`;
      parts.unshift(part);
      const selector = parts.join(" > ");
      if (document.querySelectorAll(selector).length === 1) return selector;
      node = parent;
    }
    return parts.join(" > ");
  };

  const labelFor = (el) => {
    const root = el.getRootNode && el.getRootNode();
    if (el.id) {
      const label = (root && root.querySelector ? root : document).querySelector(`label[for="${cssEscape(el.id)}"]`);
      if (label) return label.innerText.trim();
    }
    const wrapped = el.closest("label");
    if (wrapped) return wrapped.innerText.trim();
    const labelledBy = el.getAttribute("aria-labelledby");
    if (labelledBy) {
      const text = labelledBy
        .split(/\\s+/)
        .map((id) => document.getElementById(id)?.innerText?.trim())
        .filter(Boolean)
        .join(" ");
      if (text) return text;
    }
    const container = el.closest("div, section, fieldset, li, p");
    if (container) {
      const label = container.querySelector("label, legend, [class*='label' i]");
      if (label) return label.innerText.trim();
    }
    return null;
  };

  const cleanText = (text) => String(text || "").replace(/\\s+/g, " ").trim();
  const isVisible = (el) => {
    if (!el) return false;
    const style = window.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    return style.display !== "none" && style.visibility !== "hidden" && rect.width > 0 && rect.height > 0;
  };

  const headingText = (el) => {
    if (!isVisible(el)) return "";
    const text = cleanText(el.innerText || el.textContent);
    if (!text || text.length > 80) return "";
    return text;
  };

  const sectionFor = (el) => {
    const fieldset = el.closest("fieldset");
    const legend = fieldset && fieldset.querySelector("legend");
    const legendText = headingText(legend);
    if (legendText) return legendText;

    const container = el.closest("section, article, form, [class*='section' i], [class*='step' i], [class*='card' i], [class*='panel' i]");
    const scope = container || el.closest("form") || document.body;
    const fieldRect = el.getBoundingClientRect();
    const headingSelector = "h1,h2,h3,h4,h5,h6,legend,[role='heading'],[class*='heading' i],[class*='title' i]";

    const headings = Array.from(scope.querySelectorAll(headingSelector))
      .filter((node) => node !== el && isVisible(node))
      .map((node) => ({ node, text: headingText(node), rect: node.getBoundingClientRect() }))
      .filter((item) => item.text && item.rect.top <= fieldRect.top + 8)
      .sort((a, b) => {
        const vertical = b.rect.top - a.rect.top;
        if (Math.abs(vertical) > 8) return vertical;
        return Math.abs(a.rect.left - fieldRect.left) - Math.abs(b.rect.left - fieldRect.left);
      });

    if (headings.length > 0) return headings[0].text;

    let sibling = el.parentElement;
    while (sibling && sibling !== document.body) {
      let prev = sibling.previousElementSibling;
      while (prev) {
        const direct = headingText(prev);
        if (direct) return direct;
        const nested = prev.querySelector && prev.querySelector(headingSelector);
        const nestedText = headingText(nested);
        if (nestedText) return nestedText;
        prev = prev.previousElementSibling;
      }
      sibling = sibling.parentElement;
    }
    return "Current Section";
  };

  return formFieldsDeep()
    .filter(el => {
      const style = window.getComputedStyle(el);
      const rect = el.getBoundingClientRect();
      const type = (el.getAttribute("type") || "").toLowerCase();
      return style.display !== "none"
        && style.visibility !== "hidden"
        && type !== "hidden"
        && rect.width > 0
        && rect.height > 0;
    })
    .map(el => ({
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute("type") || el.type || null,
      name: el.getAttribute("name"),
      id: el.id || null,
      placeholder: el.getAttribute("placeholder"),
      label: labelFor(el),
      ariaLabel: el.getAttribute("aria-label"),
      sectionLabel: sectionFor(el),
      selector: uniqueSelector(el),
      visibleText: el.innerText || null,
    }));
}
"""


async def scan_page(page: Any) -> list[PageField]:
    fields = await page.evaluate(FIELD_SCAN_JS)
    return [PageField(**field) for field in fields if field.get("selector")]


async def page_metadata(page: Any) -> dict[str, str | None]:
    url = getattr(page, "url", None)
    title = None
    try:
        title = await page.title()
    except Exception as e:
        logger.debug("DataSnap could not read page title: %s", e)

    return {
        "page_url": url,
        "page_title": title,
        "provider_name": provider_from_url(url) or title,
    }


def provider_from_url(url: str | None) -> str | None:
    if not url:
        return None
    host = urlparse(url).hostname or ""
    host = host.removeprefix("www.")
    if not host:
        return None
    parts = host.split(".")
    if len(parts) >= 2:
        return parts[-2].upper()
    return host.upper()
