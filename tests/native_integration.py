import json,os,struct,subprocess,tempfile,time
from pathlib import Path

root=Path(__file__).resolve().parents[1]
data=tempfile.mkdtemp(prefix='deskmate-native-bridge-')
env=os.environ.copy()
env['DESKMATE_DATA_DIR']=data
env['QT_QPA_PLATFORM']='offscreen'
app=subprocess.Popen([str(root/'dist'/'DeskMate'/'DeskMate.exe')],env=env)
try:
    time.sleep(3)
    assert app.poll() is None,'DeskMate exited before bridge test'
    messages=[]
    for _ in range(2):
        message={'type':'active','browser':'firefox.exe','tabId':7,'windowId':1,
                 'title':'Local test','url':'https://example.com/test','domain':'example.com'}
        messages.append(message)
    payload=b''.join(struct.pack('<I',len(json.dumps(m).encode()))+json.dumps(m).encode() for m in messages)
    result=subprocess.run([str(root/'dist'/'DeskMate'/'DeskMateBrowserHost.exe')],input=payload,
                          capture_output=True,env=env,timeout=20)
    assert result.returncode==0,(result.stdout,result.stderr)
    responses=[]
    stream=result.stdout
    while stream:
        size=struct.unpack('<I',stream[:4])[0]
        responses.append(json.loads(stream[4:4+size]))
        stream=stream[4+size:]
    assert len(responses)==2,responses
    assert all('commands' in response for response in responses),responses
    print('Native bridge responses:',responses)
    print('Packaged app and native host integration passed')
finally:
    app.terminate()
    try: app.wait(timeout=5)
    except subprocess.TimeoutExpired: app.kill()
