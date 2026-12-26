"""Exercise media with two disposable accounts and synthetic devices on CI."""
import secrets
from playwright.sync_api import sync_playwright
base='http://127.0.0.1:8831'
with sync_playwright() as p:
    b=p.chromium.launch(args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
    def session(name):
        page=b.new_page()
        page.on("pageerror",lambda e:print(str(e)))
        page.set_default_timeout(10000)
        pw=secrets.token_urlsafe(32)
        page.goto(base+'/register/')
        for field,value in [('username',name),('password1',pw),('password2',pw)]:
            page.fill('#id_'+field,value)
        page.click('form button')
        page.fill('#id_username',name)
        page.fill('#id_password',pw)
        page.click('form button')
        page.wait_for_url(base+'/')
        page.goto(base+'/apps/chat/')
        return page
    a=session("alice")
    c=session("carol")
    a.fill('#id_recipient','carol')
    a.click('#record')
    a.wait_for_timeout(1100)
    a.click('#record')
    a.locator('#preview').wait_for()
    a.click('#send')
    c.locator('article audio').wait_for()
    print('audio received')
    a.fill('#id_recipient','carol')
    a.click('#calls summary')
    a.click('#video')
    c.click('#accept')
    a.get_by_text("Apel conectat").wait_for()
    from playwright.sync_api import expect
    expect(c.locator("#remote")).to_have_js_property("readyState", 4, timeout=10000)
    assert c.locator("#remote").evaluate("video => video.videoWidth > 0")
    for button, kind in [("#mute", "audio"), ("#camera", "video")]:
        for enabled in (False, True):
            a.click(button)
            assert a.locator("#local").evaluate(
                "(v, kind) => v.srcObject.getTracks().find(t => t.kind === kind).enabled", kind
            ) == enabled
    print('video connected')
    a.click('#hang')
    c.get_by_text('Apel încheiat').wait_for()
    print("hangup OK")
    a.click('#voice')
    c.click('#accept')
    a.get_by_text("Apel conectat").wait_for()
    c.get_by_text("Apel conectat").wait_for()
    assert c.locator('#camera').is_hidden()
    c.click('#hang')
    a.get_by_text("Apel încheiat").wait_for()
    print("audio connected and ended")
    b.close()
