import json
from test_m1 import setup
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def test_web_and_extension_locale_keys_match():
    for directory in (ROOT/'pc-hub/web/mobile/locales',ROOT/'browser-extension/locales',ROOT/'android-app/lib/l10n/locales'):
        zh=json.loads((directory/'zh-CN.json').read_text(encoding='utf-8-sig'))
        en=json.loads((directory/'en-US.json').read_text(encoding='utf-8-sig'))
        assert zh.keys()==en.keys()
        assert all(isinstance(en[k],str) and en[k].strip() and isinstance(zh[k],str) and zh[k].strip() for k in zh)

def test_release_versions_and_brand():
    manifest=json.loads((ROOT/'browser-extension/manifest.json').read_text(encoding='utf-8-sig'))
    assert manifest['version']=='0.1.0' and '灵枢台' in manifest['name']
    assert "'version':'0.1.0'" in (ROOT/'pc-hub/main.py').read_text(encoding='utf-8')
    assert 'version: 0.1.0+1' in (ROOT/'android-app/pubspec.yaml').read_text(encoding='utf-8')
    license_text=(ROOT/'LICENSE').read_text(encoding='utf-8')
    assert 'GNU AFFERO GENERAL PUBLIC LICENSE' in license_text and len(license_text)>30000

def test_language_packs_cover_static_page_text():
    from html.parser import HTMLParser
    import re
    zh=json.loads((ROOT/'pc-hub/web/mobile/locales/zh-CN.json').read_text(encoding='utf-8'))
    class Parser(HTMLParser):
        in_style=False
        def handle_starttag(self,tag,attrs):
            if tag in ('style','script'):self.in_style=True
            for key,value in attrs:
                if key in ('placeholder','alt','title','aria-label') and value and re.search('[\u4e00-\u9fff]',value):assert value in zh
        def handle_endtag(self,tag):
            if tag in ('style','script'):self.in_style=False
        def handle_data(self,value):
            value=value.strip()
            if not self.in_style and value and re.search('[\u4e00-\u9fff]',value):assert value in zh, value
    for name in ('pc-hub/web/admin.html','pc-hub/web/mobile/index.html'):
        Parser().feed((ROOT/name).read_text(encoding='utf-8'))


def test_language_discovery_is_available_before_pairing(setup):
    client,_,_,_=setup
    response=client.get('/api/ui-languages')
    assert response.status_code==200
    assert {'zh-CN','en-US'}<=set(response.json())


def test_new_locale_file_is_discovered_without_registration(setup,monkeypatch,tmp_path):
    import main
    directory=tmp_path/'mobile'/'locales';directory.mkdir(parents=True)
    (directory/'fr-FR.json').write_text('{}',encoding='utf-8')
    monkeypatch.setattr(main,'web',tmp_path)
    client,_,_,_=setup
    assert client.get('/api/ui-languages').json()==['fr-FR']
