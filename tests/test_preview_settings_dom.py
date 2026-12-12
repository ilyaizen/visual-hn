import json
from pathlib import Path

from playwright.sync_api import sync_playwright

CONTENT_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "visual-hn-previews"
    / "src"
    / "content.js"
).read_text()
OVERLAY_STYLE = (
    Path(__file__).resolve().parents[1]
    / "visual-hn-previews"
    / "styles"
    / "overlay.css"
).read_text()


def test_vhn_settings_section_stays_inside_closed_upstream_settings_content():
    """hcker.news now collapses #settings-content, not #settings-panel itself."""
    html = """
    <main>
      <div id="settings-panel" data-settings-state="closed">
        <button id="settings-toggle" class="settings-toggle" aria-expanded="false">Show</button>
        <div id="settings-sheet">
          <div id="settings-content" aria-hidden="true" inert>
            <div id="settings-tab-panels"></div>
          </div>
        </div>
      </div>
    </main>
    """

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(html)
        page.add_style_tag(content=OVERLAY_STYLE)
        page.add_script_tag(
            content="""
            window.VHN = {
              findRows: () => [],
              titleAnchor: () => null,
              titleHost: () => null,
              fetchImages: async () => new Map(),
              apiOk: true,
            };
            """
        )
        page.add_script_tag(content=CONTENT_SCRIPT)
        page.wait_for_timeout(350)

        assert page.locator(
            "#settings-content > #vhn-previews-settings-section"
        ).count() == 1
        assert page.locator(
            "#settings-panel > #vhn-previews-settings-section"
        ).count() == 0
        defaults = page.evaluate("""() => ({
          imageSize: document.querySelector('#vhn-size-trigger .vhn-dropdown-selected-text').textContent,
          aspectRatio: document.querySelector('#vhn-ar-trigger .vhn-dropdown-selected-text').textContent,
          orientation: document.querySelector('#vhn-or-trigger .vhn-dropdown-selected-text').textContent,
          position: [...document.querySelectorAll('.vhn-position-option')].find((el) => el.getAttribute('aria-checked') === 'true')?.dataset.vhnPosition,
          favicons: document.querySelector('#vhn-show-favicons').checked,
          descriptions: document.querySelector('#vhn-show-descriptions').checked,
          rankBadges: document.querySelector('#vhn-show-rank-badges').checked,
          stickyHeader: document.querySelector('#vhn-sticky-header').checked,
        })""")
        assert defaults == {
            "imageSize": "Small",
            "aspectRatio": "4:3",
            "orientation": "Landscape",
            "position": "right",
            "favicons": False,
            "descriptions": True,
            "rankBadges": True,
            "stickyHeader": False,
        }
        assert page.locator("#settings-toggle").get_attribute("aria-expanded") == "false"

        browser.close()


def test_vhn_settings_gets_dedicated_previews_tab_and_full_width_panel():
    """VHN settings live in their own full-width 'Previews' tab."""
    html = """
    <main>
      <div id="settings-panel">
        <div id="settings-content">
          <div id="settings-tablist">
            <button type="button" id="settings-tab-settings" class="settings-tab-button is-active" role="tab" aria-selected="true" tabindex="0">Main</button>
            <button type="button" id="settings-tab-filters" class="settings-tab-button" role="tab" aria-selected="false" tabindex="-1">Filters</button>
          </div>
          <div id="settings-tab-panels">
            <div id="settings-tab-panel-settings" class="settings-tab-panel is-active" role="tabpanel"><div class="settings-sections-wrapper"></div></div>
            <div id="settings-tab-panel-filters" class="settings-tab-panel" role="tabpanel" hidden><div class="settings-sections-wrapper"></div></div>
          </div>
        </div>
      </div>
    </main>
    """

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(html)
        page.add_style_tag(
            content=".settings-sections-wrapper { display: flex; flex-wrap: nowrap; gap: 24px; }"
        )
        page.add_style_tag(content=OVERLAY_STYLE)
        page.add_script_tag(
            content="""
            window.VHN = {
              findRows: () => [],
              titleAnchor: () => null,
              titleHost: () => null,
              fetchImages: async () => new Map(),
              apiOk: true,
            };
            """
        )
        page.add_script_tag(content=CONTENT_SCRIPT)
        page.wait_for_timeout(350)

        assert page.locator("#settings-tab-vhn").count() == 1
        assert (
            page.locator("#settings-tab-vhn .settings-tab-label").inner_text()
            == "Previews"
        )
        assert (
            page.locator("#settings-tab-filters").evaluate(
                "(el) => el.nextElementSibling && el.nextElementSibling.id"
            )
            == "settings-tab-vhn"
        )
        assert page.locator(
            "#settings-tab-panel-vhn > .settings-sections-wrapper > #vhn-previews-settings-section"
        ).count() == 1
        assert page.locator(
            "#settings-tab-panel-settings #vhn-previews-settings-section"
        ).count() == 0
        assert page.locator("#settings-tab-panel-vhn").is_hidden()
        layout = page.evaluate("""() => ({
          wrapperDisplay: getComputedStyle(document.querySelector('#settings-tab-panel-vhn > .settings-sections-wrapper')).display,
          sectionWidth: getComputedStyle(document.querySelector('#vhn-previews-settings-section')).width,
          sectionClientWidth: document.querySelector('#vhn-previews-settings-section').getBoundingClientRect().width,
          wrapperClientWidth: document.querySelector('#settings-tab-panel-vhn > .settings-sections-wrapper').getBoundingClientRect().width,
        })""")
        assert layout["wrapperDisplay"] == "block"
        assert layout["sectionClientWidth"] == layout["wrapperClientWidth"]

        page.locator("#settings-tab-vhn").click()
        page.wait_for_timeout(150)

        assert page.locator("#settings-tab-vhn").get_attribute("aria-selected") == "true"
        assert page.locator("#settings-tab-panel-vhn").is_visible()

        # Upstream's tab handler ignores foreign tabs — ours must clear itself.
        # (Filters activation itself is upstream's job, not present in this mock.)
        page.locator("#settings-tab-filters").click()
        page.wait_for_timeout(150)

        assert page.locator("#settings-tab-vhn").get_attribute("aria-selected") == "false"
        assert page.locator("#settings-tab-panel-vhn").is_hidden()

        browser.close()


def test_settings_sheet_stays_anchored_under_panel_when_header_unpinned():
    """Sticky header OFF must not detach #settings-sheet from .settings-panel.

    Upstream positions the sheet absolutely under the settings bar (live:
    sheet top == panel height). Making the panel `static` drops it as the
    containing block, and the sheet opens at the bottom of the document.
    """
    html = """
    <header id="header"></header>
    <main>
      <div id="settings-panel" class="settings-panel" data-settings-state="open">
        <button id="settings-toggle" class="settings-toggle" aria-expanded="true">Settings</button>
        <div id="settings-sheet"><div id="settings-content"><div id="settings-tab-panels"></div></div></div>
      </div>
      <div style="height: 2000px"></div>
    </main>
    """
    upstream_style = """
    #header { position: sticky; top: 0; height: 51px; }
    .settings-panel { position: sticky; top: 51px; height: 43px; }
    #settings-sheet { position: absolute; top: 100%; left: 0; right: 0; height: 299px; opacity: 1; }
    """

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(html)
        page.add_style_tag(content=upstream_style)
        page.add_style_tag(content=OVERLAY_STYLE)
        page.add_script_tag(
            content="""
            window.VHN = {
              findRows: () => [],
              titleAnchor: () => null,
              titleHost: () => null,
              fetchImages: async () => new Map(),
              apiOk: true,
            };
            """
        )
        page.add_script_tag(content=CONTENT_SCRIPT)
        page.wait_for_timeout(350)

        assert page.evaluate("document.documentElement.classList.contains('vhn-header-static')")
        assert page.evaluate(
            "getComputedStyle(document.querySelector('.settings-panel')).position"
        ) == "relative"
        # The sheet's containing block is the panel, so it sits directly under it.
        assert page.evaluate(
            "document.querySelector('#settings-sheet').offsetParent === document.querySelector('.settings-panel')"
        )
        sheet_top = page.evaluate(
            "document.querySelector('#settings-sheet').getBoundingClientRect().top"
        )
        panel_bottom = page.evaluate(
            "document.querySelector('.settings-panel').getBoundingClientRect().bottom"
        )
        assert abs(sheet_top - panel_bottom) < 1, (sheet_top, panel_bottom)
        # The panel must sit directly under the header, with no leftover sticky offset.
        header_bottom = page.evaluate(
            "document.querySelector('#header').getBoundingClientRect().bottom"
        )
        panel_top = page.evaluate(
            "document.querySelector('.settings-panel').getBoundingClientRect().top"
        )
        assert abs(panel_top - header_bottom) < 1, (panel_top, header_bottom)

        browser.close()


def test_image_position_reinjects_and_repositions_hover_preview():
    html = """
    <main>
      <div id="settings-panel"><div id="settings-content"></div></div>
      <article id="story"><a href="https://news.ycombinator.com/item?id=1">Story</a></article>
    </main>
    """

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(html)
        page.add_style_tag(content=OVERLAY_STYLE)
        page.add_script_tag(
            content="""
            const story = document.querySelector('#story');
            const anchor = story.querySelector('a');
            window.VHN = {
              findRows: () => [{ row: story, anchor, id: '1' }],
              titleAnchor: () => anchor,
              titleHost: () => story,
              fetchImages: async () => new Map([['1', {
                image_url: 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==',
                title: 'Story', position: 1
              }]]),
              apiOk: true,
            };
            """
        )
        page.add_script_tag(content=CONTENT_SCRIPT)
        page.wait_for_timeout(350)

        assert page.locator("#story > .vhn-thumb-wrap").evaluate(
            "(el) => el === el.parentElement.lastElementChild"
        )
        assert page.locator("#story > .vhn-thumb-wrap").evaluate(
            "(el) => el.classList.contains('vhn-pos-right')"
        )
        assert page.locator(".vhn-preview").evaluate(
            "(el) => el.getBoundingClientRect().right < el.parentElement.getBoundingClientRect().left"
        )

        page.locator('[data-vhn-position="left"]').click()
        page.wait_for_timeout(200)

        assert page.locator("#story > .vhn-thumb-wrap").evaluate(
            "(el) => el === el.parentElement.firstElementChild"
        )
        assert page.locator("#story > .vhn-thumb-wrap").evaluate(
            "(el) => el.classList.contains('vhn-pos-left')"
        )
        assert page.locator(".vhn-preview").evaluate(
            "(el) => el.getBoundingClientRect().left > el.parentElement.getBoundingClientRect().right"
        )
        assert page.locator('[data-vhn-position="left"]').get_attribute("aria-checked") == "true"
        assert page.locator('[data-vhn-position="right"]').get_attribute("aria-checked") == "false"

        browser.close()


def test_hover_preview_flips_above_viewport_bottom_and_badge_follows_right_image():
    html = """
    <main>
      <div id="settings-panel"><div id="settings-content"></div></div>
      <div style="height: 640px"></div>
      <article id="story"><a href="https://news.ycombinator.com/item?id=1">Story</a></article>
    </main>
    """

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 900, "height": 800})
        page.set_content(html)
        page.add_style_tag(content=OVERLAY_STYLE)
        page.add_script_tag(
            content="""
            const story = document.querySelector('#story');
            const anchor = story.querySelector('a');
            window.VHN = {
              findRows: () => [{ row: story, anchor, id: '1' }],
              titleAnchor: () => anchor,
              titleHost: () => story,
              fetchImages: async () => new Map([['1', {
                image_url: 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==',
                title: 'Story', position: 4
              }]]),
              apiOk: true,
            };
            """
        )
        page.add_script_tag(content=CONTENT_SCRIPT)
        page.wait_for_timeout(350)
        page.locator('#vhn-show-hover-preview').check()
        page.mouse.move(10, 10)
        page.locator('.vhn-thumb-wrap').hover()
        page.wait_for_timeout(200)

        assert page.locator('.vhn-thumb-wrap').evaluate(
            "(el) => el.classList.contains('vhn-preview-flip-y')"
        )
        preview_rect = page.locator('.vhn-preview').evaluate(
            "(el) => ({ bottom: el.getBoundingClientRect().bottom, height: el.getBoundingClientRect().height, transform: getComputedStyle(el).transform })"
        )
        assert preview_rect['bottom'] <= 800, preview_rect

        page.locator('[data-vhn-position="right"]').click()
        page.wait_for_timeout(200)
        assert page.locator('.vhn-rank-badge').evaluate(
            "(badge) => badge.getBoundingClientRect().right <= badge.parentElement.getBoundingClientRect().right"
        )
        assert page.locator('.vhn-rank-badge').evaluate(
            "(badge) => badge.getBoundingClientRect().left > badge.parentElement.getBoundingClientRect().left"
        )

        browser.close()


def test_xs_size_and_left_hckr_metrics_alignment():
    html = """
    <main>
      <div id="settings-panel"><div id="settings-content"></div></div>
      <article id="story" class="story">
        <a class="story-metrics-link">12 pts · 4 comments</a>
        <div class="story-details">
          <div class="story-title"><a href="https://example.com">Story</a></div>
          <div class="story-meta">by test · now</div>
        </div>
      </article>
    </main>
    """
    upstream_style = """
      .story { display: flex; align-items: baseline; gap: 10px; }
      .story-details { flex: 1; min-width: 0; }
    """

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(html)
        page.add_style_tag(content=upstream_style)
        page.add_style_tag(content=OVERLAY_STYLE)
        page.add_script_tag(
            content="""
            const story = document.querySelector('#story');
            const title = story.querySelector('.story-title a');
            window.VHN = {
              findRows: () => [{ row: story, anchor: title, id: '1' }],
              titleAnchor: () => title,
              titleHost: () => story.querySelector('.story-details'),
              fetchImages: async () => new Map([['1', {
                image_url: 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==',
                title: 'Story', position: 1
              }]]),
              apiOk: true,
            };
            """
        )
        page.add_script_tag(content=CONTENT_SCRIPT)
        page.wait_for_timeout(350)

        page.locator('#vhn-size-trigger').click()
        assert page.locator('[data-vhn-size="xxs"]').count() == 1
        page.locator('[data-vhn-size="xxs"]').click()
        page.wait_for_timeout(200)

        assert page.locator('#story .vhn-thumb-wrap').evaluate(
            "(el) => el.classList.contains('vhn-xxs')"
        )
        assert page.locator('#story .vhn-thumb-wrap').evaluate(
            "(el) => getComputedStyle(el).width"
        ) == '80px'
        page.locator('[data-vhn-position="left"]').click()
        page.wait_for_timeout(200)
        assert page.locator('#story').evaluate(
            "(el) => el.classList.contains('vhn-hckr-left-preview')"
        )
        assert page.locator('.story-metrics-link').evaluate(
            "(el) => getComputedStyle(el).alignSelf"
        ) == 'flex-start'

        page.locator('[data-vhn-position="right"]').click()
        page.wait_for_timeout(200)
        assert not page.locator('#story').evaluate(
            "(el) => el.classList.contains('vhn-hckr-left-preview')"
        )
        assert page.locator('.story-metrics-link').evaluate(
            "(el) => getComputedStyle(el).alignSelf"
        ) == 'auto'

        browser.close()
