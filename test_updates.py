from io import BytesIO
from tempfile import TemporaryDirectory
from updates import ASSET,REPO,release,download,Event,hashlib,Path

data=b'test-only-release'
tag='v1.10.0'
asset=dict(name=ASSET,browser_download_url=f'https://github.com/{REPO}/releases/download/{tag}/{ASSET}',size=len(data),digest='sha256:'+hashlib.sha256(data).hexdigest())
record=dict(tag_name=tag,assets=[asset])
info=release(record)
assert info[0]==tag
assert release(record,'1.11.0') is None and release(record,'1.10.0') is None
assert not release(dict(record,prerelease=True))
for bad in [dict(asset,digest=''),dict(asset,browser_download_url='https://example.com/test')]:
    try:release(dict(record,assets=[bad]))
    except ValueError:pass
    else:raise AssertionError()
with TemporaryDirectory() as folder:
    stop=Event()
    for body in [data[:-1],b'0'*len(data),data+b'!']:
        try:download(info,folder,stop,lambda n:None,lambda url:BytesIO(body))
        except ValueError:pass
        else:raise AssertionError()
        assert not list(Path(folder).iterdir())
    stop.set()
    try:download(info,folder,stop,lambda n:None,lambda url:BytesIO(data))
    except ValueError:pass
    else:raise AssertionError()
    assert not list(Path(folder).iterdir())
    stop.clear()
    path=download(info,folder,stop,lambda n:None,lambda url:BytesIO(data))
    assert path.read_bytes()==data
    path.write_bytes(b'keep')
    try:download(info,folder,stop,lambda n:None,lambda url:BytesIO(data))
    except FileExistsError:pass
    else:raise AssertionError()
    assert path.read_bytes()==b'keep'
print('PASS updater version, URL, cancellation, size, SHA-256 and no overwrite')
