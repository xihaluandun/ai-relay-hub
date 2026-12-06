import json, subprocess, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.feature_api import display_group
from core.config import with_defaults


def test_display_group_preserves_source_and_setting():
    assert display_group('codex')==display_group('chatgpt')=='ChatGPT / Codex'
    assert display_group('codex',False)=='codex'
    assert display_group('gemini')=='gemini'
    assert with_defaults({})['merge_chatgpt_codex'] is True
    assert with_defaults({'merge_chatgpt_codex':False})['merge_chatgpt_codex'] is False


def test_web_group_routes_and_view_persistence():
    model=Path(__file__).resolve().parents[1]/'web'/'mobile'/'model.js'
    js='''const m=require(process.argv[1]); const assert=require('assert');
    const s=new m.Store();s.ensure('codex','a');s.ensure('chatgpt','b');s.ensure('gemini','c');
    let g=s.groups().find(x=>x.key==='chatgpt_codex');assert.deepStrictEqual(g.sessions.map(x=>x.source).sort(),['chatgpt','codex']);
    assert.notStrictEqual(m.key('chatgpt','a'),m.key('codex','a'));
    s.mergeChatgptCodex=false;assert.strictEqual(s.groups().length,3);
    let values={};let storage={getItem:k=>values[k],setItem:(k,v)=>values[k]=v};
    assert.strictEqual(m.pickerMode(storage),'masonry');for(const v of ['large-grid','small-grid','masonry','list']){m.savePickerMode(storage,v);assert.strictEqual(m.pickerMode(storage),v)}
    assert.throws(()=>m.savePickerMode(storage,'unknown'));'''
    subprocess.run(['node','-e',js,str(model)],check=True,capture_output=True,text=True)
