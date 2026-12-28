"""Manual login only; no credential interception, automation or quota scraping."""
from urllib.parse import urlparse
from pathlib import Path


def validate_url(value):
    p = urlparse(value.strip())
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("Nhập URL HTTPS chính thức của dịch vụ, không chứa thông tin đăng nhập.")
    return value.strip()


def manual_login(profile, url):
    from playwright.sync_api import sync_playwright
    url = validate_url(url)
    Path(profile).mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        # Prefer installed Chrome; fall back to installed Edge / bundled Chromium.
        ctx = None
        errors = []
        for channel in ("chrome", "msedge", None):
            try:
                options = {"headless": False, "no_viewport": True}
                if channel:
                    options["channel"] = channel
                ctx = p.chromium.launch_persistent_context(str(profile), **options)
                break
            except Exception as exc:
                errors.append(str(exc))
        if ctx is None:
            raise RuntimeError("Không mở được Chrome/Edge/Chromium. Cài trình duyệt hoặc chạy playwright install chromium.\n" + errors[-1])
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
            except Exception:
                # User can still navigate manually when initial load fails.
                pass
            while ctx.pages:
                try:
                    ctx.pages[0].wait_for_timeout(500)
                except Exception:
                    if not ctx.pages:
                        break
        finally:
            try:
                ctx.close()
            except Exception:
                pass

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m assets.muse.browser PROFILE_DIR HTTPS_URL")
    manual_login(sys.argv[1], sys.argv[2])
