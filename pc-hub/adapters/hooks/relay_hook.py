import argparse, json, os, sys, urllib.request

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--agent',choices=['codex','antigravity','generic'],required=True)
    parser.add_argument('--mode',choices=['notify','approval'],required=True)
    args=parser.parse_args()
    try: data=json.load(sys.stdin)
    except (ValueError, OSError): data={}
    event=data.get('hook_event_name') or data.get('hookEventName') or ''
    tool=data.get('toolCall') or {}
    if not isinstance(tool,dict): tool={}
    tool_input=data.get('tool_input') or tool.get('args') or {}
    if not isinstance(tool_input,dict): tool_input={'input':tool_input}
    workspaces=data.get('workspacePaths') if isinstance(data.get('workspacePaths'),list) else []
    cwd=str(data.get('cwd') or (workspaces[0] if workspaces else ''))
    project=cwd.replace('\\','/').rstrip('/').split('/')[-1]
    if project in ('.','..'): project=''
    payload={'event':event,'source_app':args.agent,'session_id':data.get('session_id') or data.get('conversationId') or 'default','tool_name':data.get('tool_name') or tool.get('name') or '', 'command_preview':tool_input.get('command') or tool_input.get('CommandLine') or json.dumps(tool_input,ensure_ascii=False), 'message':data.get('last_assistant_message') or data.get('message') or event,'project_name':project[:120]}
    decision='ask'
    try:
        port=int(os.environ.get('AI_RELAY_PORT','8765'))
        secret=os.environ.get('AI_RELAY_HOOK_SECRET','')
        if not secret or not 1 <= port <= 65535: raise ValueError('missing settings')
        url='http://127.0.0.1:'+str(port)+'/api/hooks/'+('approval' if args.mode=='approval' else 'event')
        request=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+secret},method='POST')
        with urllib.request.urlopen(request,timeout=125 if args.mode=='approval' else 2) as response: result=json.load(response)
        if result.get('decision') in ('approve','deny'): decision=result['decision']
    except Exception: pass
    if args.mode=='approval':
        if args.agent=='codex':
            if event=='PermissionRequest' and decision!='ask': out={'hookSpecificOutput':{'hookEventName':'PermissionRequest','decision':{'behavior':'allow' if decision=='approve' else 'deny'}}}
            elif event=='PreToolUse' and decision=='deny': out={'hookSpecificOutput':{'hookEventName':'PreToolUse','permissionDecision':'deny'}}
            else: out={}
        elif args.agent=='antigravity': out={'decision':{'approve':'auto_approve','deny':'deny','ask':'ask'}[decision]}
        else: out={'decision':decision}
        print(json.dumps(out))
    elif args.agent=='antigravity': print('{}')
if __name__=='__main__': main()
