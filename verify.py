"""Run from the project root with Playwright Chromium installed."""
import csv
import shutil
import tempfile
import threading
import time
from pathlib import Path
import uvicorn
from playwright.sync_api import sync_playwright
from api import make_app

with open('input/validation-template.csv') as f:
    header,*template=list(csv.reader(f))
results=[]
def record(name,expected,observed):
    n=len(results)
    key='T%02d'%(n+1)
    if n<3:
        key,name=template[n][:2]
    results.append([key,name,expected,observed,'PASS' if expected==observed else 'FAIL','checks.log #'+key])
    print(key,observed)

with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    server=uvicorn.Server(uvicorn.Config(make_app(Path(folder)/'test.sqlite'),host='127.0.0.1',port=8173,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True)
    thread.start()
    for _ in range(100):
        if server.started: break
        time.sleep(.1)
    assert server.started
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    p=browser.new_page(viewport={'width':1380,'height':960})
    p.set_default_timeout(4000)
    base='http://127.0.0.1:8173'
    p.goto(base)
    p.wait_for_selector('#apply')
    p.screenshot(path='evidence/dashboard.png',full_page=True)
    p.click('nav button:nth-child(2)')
    p.screenshot(path='evidence/review.png',full_page=True)
    initial=p.inner_text('#total')
    p.click('#apply')
    p.wait_for_selector('#notice:not(:empty)')
    record('', '1–6 of 9 | APPLICATION-0011 moved to Pending.',initial+' | '+p.inner_text('#notice'))
    patch=base+'/applications/APPLICATION-0015/status'
    r=p.request.patch(patch,data={})
    record('','422 missing fields',str(r.status)+' '+('missing fields' if r.json()['detail'][0]['type']=='missing' else 'unexpected'))
    r=p.request.patch(patch,data=dict(actor='recruiter',expected_status='open',status='pending'))
    record('','403 open',str(r.status)+' '+p.request.get(patch).json()['status'])
    p.fill('#query','0015')
    record('Viewer assignment','Read only, 0 actions',p.inner_text('#panel p').split('.')[0]+', '+str(p.locator('#apply').count())+' actions')
    p.fill('#query','ZZZZ')
    record('Empty search','0 matches',p.inner_text('#total'))
    p.click('#clear')
    p.fill('#query','0011')
    record('Saved status','Pending',p.inner_text('#panel .tag'))
    p.on('dialog',lambda d:d.accept())
    p.click('#apply')
    p.wait_for_selector('#apply',state='detached')
    record('Finish review','Closed',p.inner_text('#panel .tag'))
    p.click('#clear')
    p.click('nav button:nth-child(4)')
    record('Closed filter','1–6 of 6',p.inner_text('#total'))
    p.click('nav button:nth-child(3)')
    record('Pending filter','1–6 of 10',p.inner_text('#total'))
    p.click('#next')
    record('Pagination','7–10 of 10',p.inner_text('#total'))
    p.set_viewport_size({'width':390,'height':844})
    p.select_option('#assignment','viewer')
    record('Mobile viewer filter','1–4 of 4',p.inner_text('#total'))
    record('Mobile width','True',str(p.evaluate('document.documentElement.scrollWidth<=innerWidth')))
    p.screenshot(path='evidence/mobile.png',full_page=True)
    p.route('**/*',lambda route:route.fulfill(path='index.html',content_type='text/html'))
    p.goto('https://sample.github.io/task03/')
    record('Static demo','1–6 of 24',p.inner_text('#total'))
    browser.close()
    server.should_exit=True
    thread.join()
with open('evidence/validation.csv','w',newline='') as f:
    csv.writer(f).writerows([header,*results])
Path('evidence/checks.log').write_text('\n'.join(f'{i} {n} | expected {e} | observed {o} | {r}' for i,n,e,o,r,_ in results))
assert all(row[4]=='PASS' for row in results)
