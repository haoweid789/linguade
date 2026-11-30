"""flow_v69 · dist 320px 首屏任务回归。

覆盖：标准诊断完成种子加载 dist/index.html 时，第一项今日任务不被固定底栏遮挡；
内容包横幅在移动端后移但保留导入与两种关闭控件，且页面无横向溢出。
"""
import json

import pytest

from conftest import SEED


@pytest.fixture
def dist_page(browser, site_url):
    ctx = browser.new_context(viewport={"width": 320, "height": 720})
    ctx.add_init_script("localStorage.setItem('linguade.v1', %s)" % json.dumps(json.dumps(SEED, ensure_ascii=False)))
    pg = ctx.new_page()
    pg.goto(site_url + "/dist/index.html")
    pg.wait_for_function(
        "document.body.dataset.route === 'home' && document.querySelector('#homeFirstWeek .fw-task')",
        timeout=20000,
    )
    yield pg
    ctx.close()


def test_dist_320_first_task_above_bottom_nav_with_pack_controls_preserved(dist_page):
    assert dist_page.locator("#packBanner").count() == 1
    assert dist_page.locator("#packBanner #importPacks").is_visible()
    assert dist_page.locator('#packBanner [data-banner-close="pack"]').is_visible()
    assert dist_page.locator('#packBanner [data-banner-forever="pack"]').is_visible()

    layout = dist_page.evaluate("""() => {
        const firstWeek = document.querySelector('#homeFirstWeek');
        const task = firstWeek.querySelector('.fw-task').getBoundingClientRect();
        const nav = document.querySelector('#mobileTabs').getBoundingClientRect();
        const pack = document.querySelector('#packBanner');
        return {
            taskBottom: Math.round(task.bottom),
            navTop: Math.round(nav.top),
            packAfterFirstWeek: !!(firstWeek.compareDocumentPosition(pack) & Node.DOCUMENT_POSITION_FOLLOWING),
            overflow: document.documentElement.scrollWidth - window.innerWidth
        };
    }""")
    assert layout["taskBottom"] <= layout["navTop"], layout
    assert layout["packAfterFirstWeek"] is True, layout
    assert layout["overflow"] <= 1, layout
