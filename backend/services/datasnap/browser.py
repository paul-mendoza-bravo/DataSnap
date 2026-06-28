"""Playwright browser session manager.

Keeps a single shared Chromium instance alive across API calls so the user
can open a form, review the proposed mappings, and fill — all on the same
page. Headed by default so the user watches the copilot work.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright

logger = logging.getLogger(__name__)


class BrowserSession:
    """Lazy singleton wrapper around one Playwright Chromium instance."""

    def __init__(self, headless: bool = False,
                 window_width: int = 720, window_height: int = 920) -> None:
        self.headless = headless
        self.window_width = window_width
        self.window_height = window_height
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._lock = asyncio.Lock()

    @property
    def is_active(self) -> bool:
        return self._page is not None and not self._page.is_closed()

    async def start(self) -> None:
        async with self._lock:
            if self.is_active:
                return
            if self._playwright is None:
                self._playwright = await async_playwright().start()
            if self._browser is None or not self._browser.is_connected():
                launch_args = []
                if not self.headless:
                    launch_args = [
                        f"--window-size={self.window_width},{self.window_height}",
                        "--window-position=24,24",
                    ]
                self._browser = await self._playwright.chromium.launch(
                    headless=self.headless, args=launch_args
                )
            self._context = await self._browser.new_context(
                viewport={"width": self.window_width - 16, "height": self.window_height - 88}
            )
            self._page = await self._context.new_page()
            logger.info("Browser session started (headless=%s)", self.headless)

    async def open(self, url: str) -> Page:
        if not self.is_active:
            await self.start()
        assert self._page is not None
        await self._page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        logger.info("Opened %s", url)
        return self._page

    async def page(self) -> Page:
        if not self.is_active:
            raise RuntimeError("No active browser page. Call /api/autofill/open first.")
        assert self._page is not None
        return self._page

    async def close(self) -> None:
        async with self._lock:
            for closer, attr in (
                (self._context, "_context"),
                (self._browser, "_browser"),
            ):
                if closer is not None:
                    try:
                        await closer.close()
                    except Exception as exc:
                        logger.debug("Error closing %s: %s", attr, exc)
                    setattr(self, attr, None)
            if self._playwright is not None:
                try:
                    await self._playwright.stop()
                except Exception as exc:
                    logger.debug("Error stopping playwright: %s", exc)
                self._playwright = None
            self._page = None
            logger.info("Browser session closed")


# Shared instance used by the API routers. Headless: the user sees and
# drives the page through the workspace live view, not a separate window.
session = BrowserSession(headless=True)


def get_session() -> BrowserSession:
    return session
