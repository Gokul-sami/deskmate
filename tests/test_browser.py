from datetime import datetime, timedelta

from desktop_companion.browser_activity import BrowserActivityManager
from desktop_companion.models import TabObservation
from desktop_companion.site_limits import SiteLimitEnforcer
from desktop_companion.storage import UsageRepository

START=datetime(2026,3,1,10).astimezone()


def test_limit_warnings_redirect_and_reopen_cycle():
    enforcer=SiteLimitEnforcer(["youtube.com"])
    assert enforcer.advance("www.youtube.com",5099,START,7)==[]
    assert enforcer.advance("youtube.com",1,START,7)[0]["minutes"]==5
    assert enforcer.advance("youtube.com",239,START,7)==[]
    assert enforcer.advance("youtube.com",1,START,7)[0]["minutes"]==1
    redirect=enforcer.advance("youtube.com",60,START,7)
    assert redirect[0]["type"]=="redirect" and redirect[0]["tabId"]==7
    assert enforcer.advance("youtube.com",300,START,7)[0]["minutes"]==5
    assert enforcer.advance("youtube.com",240,START,7)[0]["minutes"]==1
    assert enforcer.advance("youtube.com",60,START,7)[0]["type"]=="redirect"

def test_limit_reset_and_unlimited_site():
    enforcer=SiteLimitEnforcer(["instagram.com"],daily_limit=300)
    assert enforcer.advance("example.com",1000,START,1)==[]
    commands=enforcer.advance("instagram.com",300,START,1)
    assert any(command["type"]=="redirect" for command in commands)
    commands=enforcer.advance("instagram.com",299,START+timedelta(days=1),1)
    assert not any(command["type"]=="redirect" for command in commands)


def test_active_tab_session_persists_only_active_time(tmp_path):
    repository=UsageRepository(tmp_path/"browser.db")
    manager=BrowserActivityManager(repository,SiteLimitEnforcer([]))
    tab=TabObservation("chrome.exe",3,1,"Course","https://example.com/course","example.com")
    manager.process(tab,START,True)
    manager.process(tab,START+timedelta(seconds=2),True)
    manager.process(None,START+timedelta(seconds=3),False)
    rows=repository.recent_tabs(START-timedelta(days=1))
    assert len(rows)==1
    assert rows[0]["title"]=="Course"
    assert rows[0]["url"]=="https://example.com/course"
    assert rows[0]["duration_seconds"]==2
    repository.close()
