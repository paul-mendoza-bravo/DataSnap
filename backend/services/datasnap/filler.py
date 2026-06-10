from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class FillResult(BaseModel):
    ok: bool
    selector: str | None = None
    value: str
    field_label: str | None = None
    message: str = "filled"


async def fill_selector(page: Any, selector: str, value: str) -> FillResult:
    locator = page.locator(selector).first
    
    try:
        await locator.scroll_into_view_if_needed(timeout=2000)
    except Exception:
        pass
        
    try:
        # We wait for attached rather than visible, since some React apps hide inputs
        await locator.wait_for(state="attached", timeout=2000)
    except Exception:
        pass

    try:
        meta = await locator.evaluate(
            """(el) => ({
                tag: el.tagName.toLowerCase(),
                type: (el.getAttribute('type') || el.type || '').toLowerCase(),
                role: el.getAttribute('role') || '',
                currentValue: 'value' in el ? el.value : el.innerText,
            })"""
        )
    except Exception as e:
        return FillResult(ok=False, selector=selector, value=value, message="Element not found in DOM.")

    tag = meta.get("tag", "")
    field_type = meta.get("type", "")

    try:
        if tag == "select":
            await _select_option(locator, value)
        elif field_type in {"checkbox", "radio"}:
            await locator.set_checked(_truthy(value), timeout=3000, force=True)
        elif field_type == "file":
            return FillResult(ok=False, selector=selector, value=value, message="File fields are not supported.")
        else:
            # Fallback chain for click
            try:
                await locator.click(timeout=1500)
            except Exception:
                try:
                    await locator.click(timeout=1000, force=True)
                except Exception:
                    pass
            
            # Fallback chain for fill
            try:
                await locator.fill(value, timeout=2000)
            except Exception:
                try:
                    await locator.fill(value, timeout=1000, force=True)
                except Exception:
                    # Ultimate fallback: inject via JS directly
                    await locator.evaluate("(el, val) => { el.value = val; }", value)

        await _dispatch_events(locator)
        return FillResult(ok=True, selector=selector, value=value)
    except Exception as e:
        # If even JS injection fails
        return FillResult(ok=False, selector=selector, value=value, message=str(e)[:80])


async def fill_focused(page: Any, value: str) -> FillResult:
    selector = await page.evaluate(
        """() => {
            const deepActive = (root) => {
                let active = root.activeElement;
                while (active && active.shadowRoot && active.shadowRoot.activeElement) {
                    active = active.shadowRoot.activeElement;
                }
                return active;
            };
            const el = deepActive(document);
            if (!el || el === document.body) return null;
            if (!el.dataset.datasnapId) {
                el.dataset.datasnapId = `datasnap-focused-${Date.now()}`;
            }
            return `[data-datasnap-id="${el.dataset.datasnapId}"]`;
        }"""
    )
    if not selector:
        return FillResult(ok=False, value=value, message="No focused field in Sabueso Browser.")
    return await fill_selector(page, selector, value)


async def _select_option(locator: Any, value: str) -> None:
    try:
        await locator.select_option(label=value, timeout=3000)
        return
    except Exception:
        pass
    try:
        await locator.select_option(value=value, timeout=3000)
        return
    except Exception:
        pass
    await locator.select_option(index=0, timeout=3000)


async def _dispatch_events(locator: Any) -> None:
    await locator.evaluate(
        """(el) => {
            el.dispatchEvent(new Event('focus', { bubbles: true }));
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
            el.dispatchEvent(new Event('blur', { bubbles: true }));
        }"""
    )


def _truthy(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on", "checked"}
