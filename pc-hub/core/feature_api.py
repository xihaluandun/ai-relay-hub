from fastapi import APIRouter, Depends, HTTPException, Request

def display_group(source, merge=True):
    name=str(source or 'unknown')
    normalized=''.join(c for c in name.lower() if c not in ' ._-')
    return 'ChatGPT / Codex' if merge and normalized in ('chatgpt','codex') else name


def create_router(get_storage, authorized, pending_approvals, ui_config=lambda: {}):
    router=APIRouter(dependencies=[Depends(authorized)])
    @router.get('/api/history/sessions')
    def sessions(): return [{**row,'display_group':display_group(row.get('source_app'),ui_config().get('merge_chatgpt_codex',True))} for row in get_storage().sessions()]
    @router.post('/api/history/sessions')
    async def ensure_session(request: Request):
        data=await request.json();source=str(data.get('source_app','')).strip();session=str(data.get('session_id','')).strip()
        if not source or not session or len(source)>100 or len(session)>200:raise HTTPException(422,'会话信息无效')
        sid=get_storage().ensure_session(source,session,str(data.get('title',''))[:200] or None)
        return {'id':sid}
    @router.get('/api/history/search')
    def search(q:str,start_date:str=None,end_date:str=None,session_id:str=None):
        try:return get_storage().search_messages(q,start_date,end_date,session_id)
        except ValueError as exc:raise HTTPException(422,'搜索条件无效') from exc
    @router.get('/api/history/messages')
    def messages(session_id: str):
        items=get_storage().messages(session_id)
        for item in items:
            if item.get('type')=='approval_request': item['handled']=item.get('event_id') not in pending_approvals()
        return items
    @router.post('/api/history/sessions/{session_id}/read')
    def mark_read(session_id: str):
        if not get_storage().mark_read(session_id): raise HTTPException(404,'会话不存在')
        return {'ok':True}
    @router.get('/api/groups')
    def groups(): return get_storage().groups()
    @router.post('/api/groups')
    async def create_group(request: Request):
        data=await request.json()
        try:return get_storage().create_group(data.get('name',''))
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.patch('/api/groups/{group_id}')
    async def rename_group(group_id: str,request: Request):
        data=await request.json()
        try:changed=get_storage().rename_group(group_id,data.get('name',''))
        except ValueError as exc:raise HTTPException(422,str(exc))
        if not changed:raise HTTPException(404,'分组不存在')
        return {'ok':True}
    @router.delete('/api/groups/{group_id}')
    def delete_group(group_id: str):
        if not get_storage().delete_group(group_id):raise HTTPException(404,'分组不存在')
        return {'ok':True}
    @router.post('/api/sessions/{session_id}/group')
    async def assign(session_id: str,request: Request):
        data=await request.json()
        try:get_storage().assign(session_id,data.get('group_id'))
        except ValueError as exc:raise HTTPException(422,str(exc))
        return {'ok':True}
    @router.get('/api/collections')
    def collections():return get_storage().collections()
    @router.post('/api/collections')
    async def create_collection(request:Request):
        try:return get_storage().create_collection((await request.json()).get('name',''))
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.patch('/api/collections/{gid}')
    async def rename_collection(gid:str,request:Request):
        try:ok=get_storage().rename_collection(gid,(await request.json()).get('name',''))
        except ValueError as exc:raise HTTPException(422,str(exc))
        if not ok:raise HTTPException(404,'分组不存在')
        return {'ok':True}
    @router.delete('/api/collections/{gid}')
    def delete_collection(gid:str):
        if not get_storage().delete_collection(gid):raise HTTPException(404,'分组不存在')
        return {'ok':True}
    @router.post('/api/collections/{gid}/sessions/{sid}')
    def add_to_collection(gid:str,sid:str):
        try:get_storage().collection_assign(gid,sid)
        except ValueError as exc:raise HTTPException(422,str(exc))
        return {'ok':True}
    @router.delete('/api/collections/{gid}/sessions/{sid}')
    def remove_from_collection(gid:str,sid:str):
        try:get_storage().collection_assign(gid,sid,False)
        except ValueError as exc:raise HTTPException(422,str(exc))
        return {'ok':True}
    @router.get('/api/internal-groups')
    def internal_groups(source:str):return get_storage().internal_groups(source)
    @router.post('/api/internal-groups')
    async def create_internal_group(request:Request):
        data=await request.json()
        try:return get_storage().create_internal_group(data.get('source_app',''),data.get('name',''))
        except (ValueError,Exception) as exc:raise HTTPException(422,'分组无效或重名') from exc
    @router.patch('/api/internal-groups/{gid}')
    async def rename_internal(gid:str,request:Request):
        try:ok=get_storage().rename_internal(gid,(await request.json()).get('name',''))
        except Exception as exc:raise HTTPException(422,'名称无效') from exc
        if not ok:raise HTTPException(404,'分组不存在')
        return {'ok':True}
    @router.delete('/api/internal-groups/{gid}')
    def delete_internal(gid:str):
        if not get_storage().delete_internal(gid):raise HTTPException(404,'分组不存在')
        return {'ok':True}
    @router.post('/api/sessions/{sid}/internal-group')
    async def assign_internal(sid:str,request:Request):
        try:get_storage().assign_internal(sid,(await request.json()).get('group_id'))
        except ValueError as exc:raise HTTPException(422,str(exc))
        return {'ok':True}
    @router.get('/api/voice')
    def get_voice():return get_storage().voice()
    @router.post('/api/voice')
    async def save_voice(request: Request):
        try:return get_storage().save_voice(await request.json())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get('/api/checkins')
    def checkins():return get_storage().checkins()
    @router.post('/api/checkins')
    async def create_checkin(request: Request):
        data=await request.json()
        try:return get_storage().create_checkin(data.get('name',''),data.get('url',''),data.get('reminder_time','09:00'))
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post('/api/checkins/{item_id}/toggle')
    def toggle_checkin(item_id: str):
        if not get_storage().toggle_checkin(item_id):raise HTTPException(404,'签到项目不存在')
        return {'ok':True}
    @router.delete('/api/checkins/{item_id}')
    def delete_checkin(item_id: str):
        if not get_storage().delete_checkin(item_id):raise HTTPException(404,'签到项目不存在')
        return {'ok':True}
    return router
